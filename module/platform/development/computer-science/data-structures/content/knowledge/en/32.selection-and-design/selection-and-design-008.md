# Combining a Heap with a Position Table for Priority Updates

An **indexed priority queue** combines a heap with a lookup table mapping element keys to their current positions in the heap. The heap enables fast retrieval of the highest- (or lowest-) priority element; the position table finds any element by key without scanning the entire heap. When an element's priority changes, we locate it in O(1) expected time and restore heap order in O(log n).

A standard binary heap guarantees only that the smallest element sits at the root. It does not sort all elements, so finding an element by ID typically takes O(n). If an application needs operations like “decrease the priority of task 42” or “remove graph vertex v from the queue,” an index structure is needed.

The position table stores `position[key] = index`. Whenever two elements swap inside the heap, we update both corresponding positions. Together, both structures maintain one logical state: the heap manages priority ordering, while the position table tracks where each key is stored.

This lesson belongs to the **Selection and Design** chapter of the data structures course. We will build an indexed min-priority queue, define invariants between the heap and position table, implement insert/extract/change-priority/remove, analyze costs, and apply it to Dijkstra, Prim, and task schedulers.

## Learning Objectives

After this lesson, you will be able to:

- Explain why a standalone binary heap struggles with key-based priority updates.
- Describe an indexed priority queue and the role of the `key → index` table.
- State the two invariants: heap-order and position-table consistency.
- Implement a swap operation so the heap and map always stay synchronized.
- Perform insert, peek, extract-min, change-priority, and remove by key.
- Distinguish decrease-key from increase-key and select the appropriate sift direction.
- Build a heap from a collection of elements using bottom-up heapify.
- Analyze expected time and memory complexity of each operation.
- Apply indexed priority queues to Dijkstra, Prim, and scheduling.
- Recognize when to choose a lazy duplicate heap, balanced tree, or indexed heap.

## 1. The Problem: Changing the Priority of a Waiting Element

Suppose a scheduler holds these tasks:

| Task ID | Priority | Meaning |
|---|---:|---|
| compile | 8 | Compile |
| backup | 5 | Backup |
| email | 9 | Send email |
| alert | 3 | Alert |

We use a min-heap, meaning smaller priority numbers are processed first. The element with priority 3 is `alert`.

While a task is waiting, the system may receive new information: `email` must be handled urgently, changing its priority from 9 to 2. We want to update that element without deleting and rebuilding the entire heap.

With an array-only binary heap:

- The smallest element sits at index 0.
- The heap gives no guarantee about where an element with a specific ID sits.
- Finding `email` requires scanning up to n elements: O(n).
- Once found, updating priority and sifting costs O(log n).

The O(n) search step is the bottleneck. An indexed priority queue adds a map to find the index by ID in O(1) expected time.

## 2. Binary Heap Refresher

A binary heap is a complete binary tree stored in an array. For index i:

- Parent: \(\lfloor(i-1)/2\rfloor\), if i>0.
- Left child: \(2i+1\).
- Right child: \(2i+2\).

In a **min-heap**, every node is no greater than its children:

\[
priority(parent)\le priority(child).
\]

Because a complete tree has height O(log n), sift-up or sift-down traverses at most O(log n) levels.

A heap maintains only local parent-child relationships. For example, the element at index 1 may be larger than the element at index 2; a heap is not a sorted array. Therefore binary search cannot locate an arbitrary key.

### Sift-up

After inserting an element at the end of the array, compare it with its parent. If it has smaller priority than the parent, swap them and continue moving up until heap-order is restored.

### Sift-down

After replacing the root with the last element or replacing a node with another element, compare with its children. Swap with the smaller-priority child if that child is smaller than the current node; continue moving down.

## 3. Adding a Position Table: Indexed Min-Priority Queue

We maintain two structures:

1. `heap`: an array of entries in heap order.
2. `position`: a hash map mapping unique keys to indices in `heap`.

An entry can contain:

\[
(priority,\ insertionOrder,\ key).
\]

- `priority`: value used for ordering.
- `insertionOrder`: insertion sequence number for stable tie-breaking.
- `key`: unique ID of the element.

The position table only needs to store `key → index`. To read the current priority, look up the index and read the entry from the heap.

Example:

~~~text
heap:
index      0             1             2             3
        (3,alert)    (5,backup)    (9,email)    (8,compile)

position:
alert   -> 0
backup  -> 1
email   -> 2
compile -> 3
~~~

In this diagram, the heap satisfies min-heap order: 3 at the root, 5 and 9 on the next level, and 8 as a child of 5. The map locates `email` at index 2 immediately in expected constant time.

## 4. Two Invariants That Must Be Maintained

An indexed priority queue is correct when both the heap and map remain mutually consistent.

### Invariant 1: Heap-Order

For every index i>0:

\[
heap[parent(i)]\preceq heap[i],
\]

where comparison checks `priority` first, then `insertionOrder` to break ties.

### Invariant 2: `position` Is the Inverse Mapping of `heap`

For every index i:

\[
position[heap[i].key]=i.
\]

At the same time:

- Each key appears exactly once in the heap.
- Each key in the map corresponds to an entry in the heap.
- `len(position) == len(heap)`.
- No map index lies outside `0..len(heap)-1`.

If the heap swaps two entries without updating the map accordingly, subsequent key-based updates will touch the wrong element. Therefore every swap must go through a single function responsible for updating the map.

### Why Are Unique Keys Required?

The map `key → index` identifies only a single position. Allowing two entries with the same key means the map cannot represent both. If an application needs multiple tasks of the same kind, assign a distinct task ID to each task.

Keys must also be hashable and keep consistent equality/hash rules for as long as they remain in the queue. Do not mutate fields affecting the hash of an object currently used as a key.

## 5. The Swap Function Is the Critical Synchronization Point

When two entries at indices i and j are swapped:

1. Swap `heap[i]` and `heap[j]`.
2. Write `position[heap[i].key] = i`.
3. Write `position[heap[j].key] = j`.

Pseudocode:

~~~text
swap(i, j):
    heap[i], heap[j] = heap[j], heap[i]
    position[heap[i].key] = i
    position[heap[j].key] = j
~~~

All sift-up and sift-down operations must use this swap function. If any code swaps elements directly in the array, the position table becomes stale.

When i=j, the function can return immediately. This does not affect correctness.

## 6. Core Operations

### Insert

To insert `(key, priority)`:

1. Verify `key` does not already exist.
2. Append the entry to the end of the heap.
3. Record the last index in the map.
4. Sift-up from the new index.

Checking duplicate keys in the map takes O(1) expected time; sift-up takes O(log n). Total is O(log n).

### Peek-min

Return the entry at `heap[0]` without removing it. If the heap is empty, raise an error or return an empty result per the API. Time is O(1).

### Extract-min

1. Save the entry at the root.
2. Swap the root with the last entry.
3. Remove the last entry from the heap and delete its key from the map.
4. If the heap is non-empty, sift-down from the root.
5. Return the extracted entry.

Time is O(log n), plus O(1) expected hash map operations.

### Change-priority

For an existing key:

1. Find index via `position[key]`.
2. Save the old priority.
3. Replace the priority in the entry, preserving `key` and `insertionOrder`.
4. If the new priority is smaller, sift-up.
5. If the new priority is larger, sift-down.
6. If unchanged, no sifting is needed.

A node in a heap can violate heap-order only with its parent or its children. Moving up to fix parent relations or moving down to fix child relations suffices; rebuilding the whole heap is unnecessary.

### Decrease-key and Increase-key

- `decrease_priority(key, p)`: requires p to be smaller than the current priority; only sift-up is needed in a min-heap.
- `increase_priority(key, p)`: requires p to be larger than the current priority; only sift-down is needed.
- `change_priority`: accepts both directions and selects the appropriate direction.

Never call decrease-key with a value larger than the old priority and still only sift-up; that can violate heap-order with children.

## 7. Removing an Element by Key

Removing an arbitrary element is difficult with a heap alone because its position must be found first. With a position table:

1. Look up index i from `position[key]`.
2. Save the entry to be removed.
3. Pop the last entry from the end of the heap.
4. Delete `key` from the map.
5. If i is still within the heap, place the last entry at i and update its map entry.
6. If the replacement entry is smaller than its parent, sift-up; otherwise, sift-down.
7. Return the removed entry.

Why choose the direction? The last entry might be smaller than the parent of position i, or larger than one of its two children. Checking the violated direction suffices.

Time is O(log n). The map locates the index in O(1) expected time, and repairing the heap takes O(log n).

## 8. Complete Python Implementation

The example below builds an **indexed min-priority queue** with unique keys, consistently comparable priorities, and stable tie-breaking by insertion order. Entries are stored as tuples `(priority, order, key)`; keys do not need to be comparable with one another.

~~~python
class IndexedMinPriorityQueue:
    """Min-priority queue with O(1) expected key-to-index lookup."""

    def __init__(self, items=()):
        self.heap = []
        self.position = {}
        self._next_order = 0

        # Build the array and reverse index.
        for key, priority in items:
            if key in self.position:
                raise ValueError(f"duplicate key: {key!r}")
            index = len(self.heap)
            self.heap.append((priority, self._next_order, key))
            self.position[key] = index
            self._next_order += 1

        # Floyd bottom-up heap construction: O(n).
        for index in range(len(self.heap) // 2 - 1, -1, -1):
            self._sift_down(index)

    def __len__(self):
        return len(self.heap)

    def __contains__(self, key):
        return key in self.position

    @staticmethod
    def _less_entry(a, b):
        # Priorities must define a consistent strict ordering.
        if a[0] < b[0]:
            return True
        if b[0] < a[0]:
            return False
        return a[1] < b[1]

    def _swap(self, i, j):
        if i == j:
            return

        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]
        self.position[self.heap[i][2]] = i
        self.position[self.heap[j][2]] = j

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if not self._less_entry(self.heap[index], self.heap[parent]):
                break
            self._swap(index, parent)
            index = parent
        return index

    def _sift_down(self, index):
        size = len(self.heap)

        while True:
            left = 2 * index + 1
            right = left + 1
            smallest = index

            if left < size and self._less_entry(
                self.heap[left], self.heap[smallest]
            ):
                smallest = left

            if right < size and self._less_entry(
                self.heap[right], self.heap[smallest]
            ):
                smallest = right

            if smallest == index:
                break

            self._swap(index, smallest)
            index = smallest

        return index

    def peek_min(self):
        if not self.heap:
            raise IndexError("peek from an empty priority queue")
        priority, _, key = self.heap[0]
        return key, priority

    def push(self, key, priority):
        if key in self.position:
            raise ValueError(f"duplicate key: {key!r}")

        index = len(self.heap)
        entry = (priority, self._next_order, key)
        self._next_order += 1

        self.heap.append(entry)
        self.position[key] = index
        self._sift_up(index)

    def _remove_at(self, index):
        removed = self.heap[index]
        last = self.heap.pop()
        del self.position[removed[2]]

        if index < len(self.heap):
            self.heap[index] = last
            self.position[last[2]] = index

            if index > 0:
                parent = (index - 1) // 2
            else:
                parent = None

            if parent is not None and self._less_entry(
                self.heap[index], self.heap[parent]
            ):
                self._sift_up(index)
            else:
                self._sift_down(index)

        return removed

    def pop_min(self):
        if not self.heap:
            raise IndexError("pop from an empty priority queue")

        priority, _, key = self._remove_at(0)
        return key, priority

    def priority_of(self, key):
        if key not in self.position:
            raise KeyError(key)
        index = self.position[key]
        return self.heap[index][0]

    def change_priority(self, key, new_priority):
        if key not in self.position:
            raise KeyError(key)

        index = self.position[key]
        old_entry = self.heap[index]
        new_entry = (new_priority, old_entry[1], key)
        self.heap[index] = new_entry

        if self._less_entry(new_entry, old_entry):
            self._sift_up(index)
        elif self._less_entry(old_entry, new_entry):
            self._sift_down(index)

        return old_entry[0]

    def decrease_priority(self, key, new_priority):
        old_priority = self.priority_of(key)
        if not new_priority < old_priority:
            raise ValueError("new priority must be strictly smaller")
        return self.change_priority(key, new_priority)

    def increase_priority(self, key, new_priority):
        old_priority = self.priority_of(key)
        if not old_priority < new_priority:
            raise ValueError("new priority must be strictly larger")
        return self.change_priority(key, new_priority)

    def remove(self, key):
        if key not in self.position:
            raise KeyError(key)

        index = self.position[key]
        priority, _, removed_key = self._remove_at(index)
        return removed_key, priority


queue = IndexedMinPriorityQueue([
    ("compile", 8),
    ("backup", 5),
    ("email", 9),
    ("alert", 3),
])

assert queue.peek_min() == ("alert", 3)
assert queue.priority_of("email") == 9

queue.decrease_priority("email", 2)
assert queue.peek_min() == ("email", 2)
assert queue.pop_min() == ("email", 2)

queue.increase_priority("compile", 10)
assert queue.priority_of("compile") == 10

assert queue.remove("backup") == ("backup", 5)
assert "backup" not in queue
assert queue.pop_min() == ("alert", 3)
assert queue.pop_min() == ("compile", 10)
assert len(queue) == 0
~~~

### Reading the Code via Invariants

- `position` is built alongside the heap and always maps keys to their current index.
- `_swap` is the only place that exchanges two entries; it updates the map immediately after swapping in the array.
- `_sift_up` and `_sift_down` only call `_swap`.
- `_remove_at` deletes the removed element's map entry, then updates the last entry's index if that entry moves into the vacated slot.
- `change_priority` preserves `insertionOrder`, so changing priority does not break FIFO tie-breaking when two priorities are equal.
- `__init__` uses bottom-up heapify; calling push n times is unnecessary.

In Python, keys must be hashable. Priorities must support comparison forming a consistent ordering; do not use NaN because NaN lacks a standard total order. The example uses integers, which satisfy this requirement.

## 9. Step-by-Step Update Illustration

Initially, the heap and map might be:

~~~text
heap:
0: alert(3)
1: backup(5)
2: email(9)
3: compile(8)

position:
alert=0, backup=1, email=2, compile=3
~~~

Update `email` from 9 down to 2:

1. Look up `position[email]`, getting index 2.
2. Update entry at index 2 to `email(2)`.
3. Parent of index 2 is index 0, holding `alert(3)`.
4. Since 2<3, swap index 2 with index 0.
5. The swap function updates the map: `email=0`, `alert=2`.

Result:

~~~text
heap:
0: email(2)
1: backup(5)
2: alert(3)
3: compile(8)

position:
email=0, backup=1, alert=2, compile=3
~~~

A single sift-up suffices. If priority increases, the element may need to sift-down across one or more levels.

### Removing a Middle Node

This standalone example illustrates the case requiring sift-down. Suppose a valid heap is:

~~~text
index:   0      1       2       3       4       5       6
entry:  root1  alpha3  gamma2  delta4  eps5    zeta6   beta7
~~~

Remove `alpha` at index 1:

1. Take the last entry `beta(7)`, place it at index 1, and remove index 6.
2. Update `position[beta]=1` and delete `position[alpha]`.
3. The two children of index 1 are index 3 (`delta(4)`) and index 4 (`eps(5)`).
4. Since `beta(7)` is larger than the smaller child `delta(4)`, swap index 1 with index 3.
5. The swap function updates `position[beta]=3` and `position[delta]=1`.

The new heap has root1, gamma2, delta4, beta7, eps5, zeta6; heap-order is restored and the map still points to exact positions.

## 10. Complexity Analysis

Let n be the number of elements currently in the queue. Hash map operations take O(1) expected time; heap operations traverse height O(log n).

| Operation | Time |
|---|---:|
| Check if key exists | O(1) expected |
| Get priority by key | O(1) expected |
| Peek-min | O(1) |
| Insert/push | O(log n) expected |
| Extract-min/pop | O(log n) expected |
| Decrease-key | O(log n) expected |
| Increase-key | O(log n) expected |
| Change-priority | O(log n) expected |
| Remove by key | O(log n) expected |
| Build via heapify | O(n) expected |
| Memory | O(n) |

The word “expected” appears because the map is typically a hash table. If hashing distributes poorly or many collisions occur, map operations can be slower than O(1). Sifting itself remains bounded by O(log n).

### Why Is Heapify O(n) Rather Than O(n log n)?

Nodes near the leaves have very few levels to sift down; only a small number of nodes near the root can traverse many levels. The total work of bottom-up heapify is:

\[
\sum_{h=0}^{\lfloor\log n\rfloor} O\left(\frac{n}{2^{h+1}}h\right)=O(n).
\]

The position table is populated as entries are appended to the array, taking O(n) expected map operations; total build remains O(n) expected.

## 11. Applications: Dijkstra and Prim

### Dijkstra

Dijkstra's algorithm must repeatedly pick the unprocessed vertex with the smallest tentative distance. When a better path is found to a vertex already in the queue, decrease-key is needed.

With an indexed priority queue:

~~~text
dist[source] = 0
push(source, 0)

while queue is not empty:
    u, du = pop_min()
    mark u as settled

    for each edge (u, v, weight):
        if v is settled:
            continue

        candidate = du + weight
        if candidate < dist[v]:
            dist[v] = candidate
            if v is in queue:
                decrease_priority(v, candidate)
            else:
                push(v, candidate)
~~~

With non-negative edge weights, a vertex popped with its shortest distance never needs to be re-added to the queue. Each vertex has at most one entry in the queue; each edge can trigger at most one useful priority update.

With an adjacency list and a binary indexed heap, complexity is:

\[
O((V+E)\log V)
\]

and the queue holds at most O(V) entries.

### Prim

Prim's algorithm picks the lightest edge connecting the current spanning tree to a vertex not yet in the tree. Each non-tree vertex has a key equal to the best known connecting edge weight. When a lighter edge is found, update the key via decrease-key.

An indexed priority queue guarantees each vertex appears at most once in the queue. With a binary heap, time is O(E log V) (often written O((V+E) log V)).

### Task Scheduling

A scheduler can use task ID as the key and deadline/priority as the priority. When a deadline changes, the scheduler calls `change_priority(task_id, new_deadline)`. The position table avoids scanning the queue to locate the task.

## 12. Comparison with Other Organizations

| Structure | Peek Min | Extract Min | Update Priority by Key | Memory |
|---|---:|---:|---:|---:|
| Unsorted array | O(n) | O(n) | O(1) if position is known | O(n) |
| Sorted array | O(1) | O(1) if popping from appropriate end | O(n) due to shifting | O(n) |
| Standard binary heap | O(1) | O(log n) | O(n) to find key + O(log n) sift | O(n) |
| Indexed binary heap | O(1) | O(log n) | O(log n) expected | O(n) |
| Balanced BST by priority | O(log n), or O(1) with min cache | O(log n) | O(log n) with handle/secondary index | O(n) |
| Lazy duplicate heap | O(1) | O(log m) | Push new entry; skip stale entry on pop | Can be O(E) entries |

In the table, m is the entry count, which can exceed the logical element count n because a lazy duplicate heap retains old entries. In Dijkstra, m can grow with edge relaxations.

### Indexed Heap or Lazy Duplicate?

An indexed heap fits when:

- A single entry per key is needed.
- Decrease-key/change-priority operations are frequent.
- Bounding the queue to O(V) elements in Dijkstra/Prim is desired.
- The position map can be maintained accurately.

A lazy duplicate heap fits when:

- Simpler code is desired.
- In-place deletion or updating of old entries is not required.
- Tolerating stale entries and skipping them on pop is acceptable.
- The extra memory remains within limits.

Neither option is universally better. For workloads with few priority updates, a lazy duplicate heap can suffice; for workloads with dense ID-based updates, an indexed heap usually controls entry count better.

## 13. Common Mistakes

1. **Forgetting to update the map inside swap:** keys point to stale indices and later updates mutate the wrong entry.
2. **Updating only one of the two keys on swap:** the map ceases to be the inverse of the heap.
3. **Allowing duplicate keys:** one key cannot map to two positions.
4. **Using mutable keys as hash keys:** if hash/equality changes, the map may fail to locate the key.
5. **Decrease-key followed by sift-down:** an element smaller than its parent needs to move up.
6. **Increase-key followed by sift-up:** an element larger than its children may need to move down.
7. **Always sifting in one direction in change-priority:** updates can go either up or down.
8. **Deleting a middle element without fixing the last entry:** leaves a hole and breaks completeness.
9. **Removing an entry while forgetting to delete its key from the map:** map retains a key no longer in the heap.
10. **Moving the last entry to the vacated index without updating the map:** subsequent updates will hit the wrong position.
11. **Failing to check both parent and children after removal:** the replacement entry can violate heap-order in either direction.
12. **Comparing solely by priority when FIFO on ties is wanted:** equal-priority tasks can reorder unpredictably.
13. **Letting keys participate in tuple comparison:** incompatible or unorderable keys fail on priority ties; use insertionOrder as the tie-breaker.
14. **Using NaN as priority:** comparisons fail to form a consistent order.
15. **Assuming map operations are O(1) in every case:** that is expected hash table time, not an absolute worst-case bound.
16. **Using an indexed heap for every priority queue:** if key-based lookup/removal is unneeded, a plain binary heap is simpler.

## 14. Self-Check Exercises

**Question 1.** Why does a standard binary heap need O(n) to find an element by key?

**Question 2.** What information does the `position` table store?

**Question 3.** State the two invariants of an indexed min-heap.

**Question 4.** Why must all swaps go through a single swap function?

**Question 5.** When priority decreases in a min-heap, which direction should you sift and why?

**Question 6.** When priority increases, which direction should you sift?

**Question 7.** If an element at index i is removed and the last entry is placed at i, which relation determines whether to sift-up or sift-down?

**Question 8.** Why are unique keys required?

**Question 9.** Why does `change-priority` take O(log n) expected time even though it queries a hash map?

**Question 10.** Why is bottom-up heapify O(n) instead of O(n log n)?

**Question 11.** In Dijkstra's algorithm, how does an indexed heap bound entry count and which operation does it support?

**Question 12.** When can a lazy duplicate heap be a more sensible choice than an indexed heap?

### Answer Hints

1. A heap enforces only parent-child ordering; it does not sort the entire array, so binary search cannot find keys.
2. It maps each key to its current index in the heap array.
3. Heap-order: parent is no greater than child; inverse map: `position[heap[i].key] = i` for all i.
4. Because swapping must update both the array and two map entries; separating the logic risks leaving one side out of sync.
5. Sift-up, because the updated node may now be smaller than its parent.
6. Sift-down, because the updated node may now be larger than one of its children.
7. If the replacement entry is smaller than its parent, sift-up; otherwise sift-down to restore order with children.
8. One key can map to only one index; duplicate keys prevent the map from representing both entries.
9. Map lookup is O(1) expected; replacing the entry and sifting across tree height takes O(log n).
10. Most nodes sit near the leaves and can move down very few levels; total steps across all nodes is O(n).
11. At most one entry per vertex, and decrease-key when a shorter distance is found.
12. When simpler code is preferred, updates are not too dense, and keeping stale entries to skip on pop is acceptable.

## Takeaways

An indexed priority queue combines a binary heap with a `key → index` hash map. The heap keeps the minimum-priority element at the root; the map locates any key in O(1) expected time. Two invariants must always hold: heap-order and `position[heap[i].key] == i`.

Every swap must update the map. Insert, extract-min, change-priority, decrease-key, increase-key, and remove by key each require at most one sift path, costing O(log n) expected time; peek-min is O(1), building via bottom-up heapify is O(n), and memory is O(n).

This structure is valuable when an application frequently updates priorities by ID, such as in Dijkstra, Prim, and schedulers. If key-based lookup/removal is unnecessary, a standard binary heap usually suffices; if simpler code is preferred and stale entries are acceptable, a lazy duplicate heap is also a practical choice.
