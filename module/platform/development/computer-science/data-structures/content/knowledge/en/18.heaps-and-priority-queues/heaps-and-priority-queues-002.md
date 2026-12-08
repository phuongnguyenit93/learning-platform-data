# Min-Heap, Max-Heap, and the Partial-Order Invariant

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Study invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Heaps and Priority Queues

## Learning Objectives

After this lesson, you can:

1. Distinguish the **structural invariant** of a heap (complete binary tree) from the **partial-order invariant**.
2. State the exact rules of a **min-heap** and a **max-heap**.
3. Explain why a heap only enforces parent–child relationships rather than sorting the entire array.
4. Represent a heap in an array and compute parent, left-child, and right-child indices.
5. Describe `peek`, `push`, `pop`, `sift_up`, `sift_down`, and bottom-up heap construction.
6. Analyze O(1), O(log n), and O(n) operation times and prove why build-heap is O(n).
7. Choose a min-heap or max-heap for a priority queue and handle duplicate priority keys.

## 1. Why Do We Need a Heap?

A job-processing system has many pending tasks. Each task has a priority; the system needs to extract the next highest-priority task. If every extraction requires scanning the whole list to find the best element, a single extraction costs O(n).

A **binary heap** organizes data so the best element always sits at the root:

- **Min-heap:** the element with the smallest key sits at the root.
- **Max-heap:** the element with the largest key sits at the root.

We can read the root element in O(1), insert a new element in O(log n), and extract the root element in O(log n).

For example, if smaller numbers mean higher priority, the queue:

~~~text
Task:         A    B    C    D
Priority:     8    2    5    3
~~~

A min-heap lets us extract the task with priority 2 first, followed by 3, 5, 8 (assuming no priority updates in between).

**A heap fits when we frequently need the minimum or maximum element**, without needing to keep all data in fully sorted order.

## 2. Two Distinct Invariants of a Heap

A binary heap must satisfy **two independent conditions**.

### 2.1. Structural Invariant: Complete Binary Tree

A binary heap has the shape of a **complete binary tree**:

- Every level, except possibly the last, is completely filled.
- The last level is filled from left to right, with no gaps in between.

Valid example:

~~~text
            1
          /   \
         3     2
        / \   /
       7   6 5
~~~

Invalid example:

~~~text
            1
          /   \
         3     2
          \   /
           6 5
~~~

In the second diagram, the left child of 3 is left empty while it has a right child; the last level is not filled contiguously from left to right.

Completeness keeps the heap height O(log n) and enables storing the tree in a **contiguous array** without left/right pointers.

### 2.2. Partial-Order Invariant: Parent Is No Lower Priority Than Child

In a **min-heap**, for every child node:

~~~text
key(parent) <= key(child)
~~~

In a **max-heap**:

~~~text
key(parent) >= key(child)
~~~

Min-heap example:

~~~text
             1
           /   \
          3     2
         / \   /
        7   6 5
~~~

Max-heap example:

~~~text
             9
           /   \
          6     8
         / \   /
        2   4 7
~~~

Both structure and order conditions are required:

- A complete tree with wrong parent–child order is not a heap.
- Keys with valid parent–child relations in an incomplete tree do not form a **binary heap** under our model.

## 3. What Does "Partial Order" Mean?

A min-heap only requires **each parent to be less than or equal to its direct children**. By following paths from the root, it follows that an ancestor is no larger than its descendants. However, between two nodes in different branches, a heap imposes no ordering.

Consider:

~~~text
             1
           /   \
          4     2
         / \   / \
        9   6 7   3
~~~

This is a valid min-heap because:

- 1 ≤ 4 and 1 ≤ 2.
- 4 ≤ 9 and 4 ≤ 6.
- 2 ≤ 7 and 2 ≤ 3.

Yet:

- 4 is greater than 2: no problem, because they are siblings.
- 9 is greater than 3: also no violation, because they lie in different branches.
- The array representing the heap does not have to be ascending from left to right.

### 3.1. A Heap Is Not a BST

In a BST, all keys in the left subtree are smaller than the node and all keys in the right subtree are larger than the node (assuming distinct keys). In a min-heap, both left and right children can be larger than the parent, and there is no mandatory ordering between the two subtrees.

| Structure | Order Invariant | Extremum Element |
| --- | --- | --- |
| **Min-heap** | Parent ≤ child | Smallest at root |
| **Max-heap** | Parent ≥ child | Largest at root |
| **BST** | Entire left subtree < node < entire right subtree | Min at leftmost node, max at rightmost node |

### 3.2. What If We Want the Second-Smallest Element?

In a min-heap with **distinct keys**, the root is the smallest element and the second-smallest element must be **one of the root's two direct children**, because any deeper node has one of those two children as an ancestor and cannot be smaller than its ancestor.

Hence, the second-smallest element is the minimum of the existing root children (if the heap has at least two nodes). When duplicate keys are allowed, a descendant can equal the root and become the second element in multiset order; in that case, checking only the two direct children cannot locate that second element by position. Finding the third-smallest element also requires checking additional candidates.

## 4. Array Representation of a Heap

Because a complete tree has no gaps between positions, we store the nodes in **level order** inside an array.

~~~text
             1
           /   \
          3     2
         / \   /
        7   6 5

Array:
index:  0  1  2  3  4  5
value: [1, 3, 2, 7, 6, 5]
~~~

With 0-based indexing, a node at index i has:

~~~text
parent(i) = (i - 1) // 2       if i > 0
left(i)   = 2*i + 1
right(i)  = 2*i + 2
~~~

With 1-based indexing:

~~~text
parent(i) = i // 2
left(i)   = 2*i
right(i)  = 2*i + 1
~~~

In this lesson, all code examples use **0-based indexing**.

### 4.1. Index Calculation on an Example

For array `[1, 3, 2, 7, 6, 5]`:

| Index i | Value | Parent index | Left index | Right index |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | None | 1 | 2 |
| 1 | 3 | 0 | 3 | 4 |
| 2 | 2 | 0 | 5 | 6 (out of bounds) |
| 3 | 7 | 1 | 7 | 8 (out of bounds) |
| 4 | 6 | 1 | 9 | 10 (out of bounds) |
| 5 | 5 | 2 | 11 | 12 (out of bounds) |

A child index exists when it is less than `len(heap)`. There is no need to store null pointers for nonexistent positions.

### 4.2. Why Is Height O(log n)?

A complete binary tree has height approximately log₂(n). Each full level contains twice as many nodes as the previous level:

~~~text
Level 0: 1 node
Level 1: 2 nodes
Level 2: 4 nodes
...
Level h: at most 2^h nodes
~~~

The total number of nodes across h levels grows exponentially. Thus maximum depth is O(log n). This underpins why operations traversing a single root-to-leaf path run in O(log n).

## 5. How Is the Heap Invariant Maintained?

Consider the min-heap:

~~~text
             2
           /   \
          5     4
         / \   /
        9   8 7
~~~

If key 1 is appended at the end of the array, we get:

~~~text
             2
           /   \
          5     4
         / \   / \
        9   8 7   1
~~~

The structure remains a complete tree because the new element goes into the next empty slot on the last level. However, the ordering invariant is violated: 1 is smaller than parent 4.

We must move 1 up by **swapping with its parent whenever it is smaller than its parent**. Repeat until no violation remains or it reaches the root.

~~~text
After first swap:

             2
           /   \
          5     1
         / \   / \
        9   8 7   4

After next swap:

             1
           /   \
          5     2
         / \   / \
        9   8 7   4
~~~

This is **sift-up** (also called bubble-up).

When removing the root, we do the reverse:

1. Save the root element to return.
2. Move the last array element to the root.
3. If the new root is larger than either child, swap with the smaller child.
4. Repeat downward until no violation remains.

This is **sift-down** (also called bubble-down).

## 6. Sift-Up: Repairing the Heap from a Leaf Upward

For a min-heap, at index i:

1. Compute `parent = (i - 1) // 2`.
2. If `heap[i]` is not smaller than `heap[parent]`, stop.
3. If smaller, swap the two elements and continue at `parent`.

For a max-heap, invert the comparison condition: stop when the child is not larger than its parent.

~~~python
def sift_up_min(data, index):
    while index > 0:
        parent = (index - 1) // 2
        if data[parent] <= data[index]:
            break
        data[parent], data[index] = data[index], data[parent]
        index = parent
~~~

### 6.1. Why Only Traverse One Path Upward?

When inserting a new element, all existing parent–child relations stay valid because no old values moved. Only the edge connecting the new element to its parent can be wrong.

After swapping the new element with its parent:

- The node moved downward is the old parent. Its relationships with the old parent's existing children stay valid because its value did not change relative to those children.
- The new node moves up. Only its relationship with its new parent can still be wrong.

Thus, we only need to continue along the path from the initial position up to the root.

### 6.2. Complexity

Sift-up traverses at most the heap height, which is O(log n). Each step performs one comparison and at most one swap.

## 7. Sift-Down: Repairing the Heap from the Root Downward

After removing the root and placing the last element at the front, the invariant can only fail at the new root. The left and right subtrees remain valid heaps.

For a min-heap, at index i:

1. Compute left and right child indices.
2. Pick the **child with the smallest key** among existing children.
3. If the parent is not larger than the smallest child, stop.
4. If the parent is larger than the smallest child, swap them and continue at the chosen child's index.

~~~python
def sift_down_min(data, index):
    n = len(data)

    while True:
        left = 2 * index + 1
        right = 2 * index + 2
        smallest = index

        if left < n and data[left] < data[smallest]:
            smallest = left

        if right < n and data[right] < data[smallest]:
            smallest = right

        if smallest == index:
            break

        data[index], data[smallest] = data[smallest], data[index]
        index = smallest
~~~

### 7.1. Why Pick the Smaller Child?

Suppose:

~~~text
          1
        /   \
       3     2
~~~

If we replace the root with 4, both edges violate order:

~~~text
          4
        /   \
       3     2
~~~

If we swap 4 with left child 3:

~~~text
          3
        /   \
       4     2
~~~

The heap is still invalid because 3 is larger than right child 2. Swapping with the smaller child (2) keeps repair valid:

~~~text
          2
        /   \
       3     4
~~~

If there is only one child, pick that single child.

### 7.2. Loop Invariant During Sift-Down

Before starting, both subtrees of the position being repaired are valid heaps. When swapping the parent with the smallest child:

- The old parent moves down to the child's position.
- The smallest child moves up to the parent's position.
- The relationship with the other subtree at the parent's position is guaranteed because the chosen child was the smallest.
- Only the old parent's new position can still violate order with its children.

Therefore, continuing sift-down at the new position suffices.

### 7.3. Complexity

Sift-down traverses at most the heap height, so O(log n). Auxiliary space is O(1) when implemented iteratively.

## 8. Min-Heap and Max-Heap Are Symmetric

Min-heap and max-heap algorithms are structurally identical. Only the comparison relationship changes:

| Component | Min-heap | Max-heap |
| --- | --- | --- |
| Parent–child invariant | parent ≤ child | parent ≥ child |
| Root element | Smallest | Largest |
| Sift-up swaps when | child < parent | child > parent |
| Sift-down picks | Smallest child | Largest child |
| Sift-down stops when | parent ≤ all children | parent ≥ all children |
| Example application | Get earliest deadline | Get highest score |

Given the same set of distinct values, an array valid as a min-heap is not necessarily valid as a max-heap.

### 8.1. Example

~~~text
Min-heap:
             1
           /   \
          3     2
         / \
        7   6

Max-heap:
             7
           /   \
          6     2
         / \
        1   3
~~~

The arrays above are just two valid organizations; there is no single unique shape for a given set of keys.

## 9. Basic Operations and Complexity

### 9.1. Peek

Return the root element without removing it:

~~~python
def peek_min(data):
    if not data:
        raise IndexError("peek from empty heap")
    return data[0]
~~~

Because the root always holds the smallest element of a min-heap, this operation is O(1).

### 9.2. Push

~~~python
def push_min(data, value):
    data.append(value)
    sift_up_min(data, len(data) - 1)
~~~

Appending at the end keeps the tree complete; sift-up repairs the ordering invariant. Time is O(log n).

### 9.3. Pop

~~~python
def pop_min(data):
    if not data:
        raise IndexError("pop from empty heap")

    result = data[0]
    last = data.pop()

    if data:
        data[0] = last
        sift_down_min(data, 0)

    return result
~~~

Extract the root, move the last element to the root, then sift-down. Time is O(log n), except when the heap has one element, which is O(1).

### 9.4. Cost Table

Let n be the number of elements in the heap:

| Operation | Time | Auxiliary Space | Explanation |
| --- | --- | --- | --- |
| Peek min/max | O(1) | O(1) | Read index 0 |
| Push | O(log n) | O(1) | Append and sift-up |
| Pop min/max | O(log n) | O(1) | Replace root and sift-down |
| Sift-up/down | O(log n) | O(1) | Traverse one path |
| Bottom-up build-heap | O(n) | O(1) outside array | Repair internal nodes in reverse order |
| Search arbitrary value | O(n) | O(1) | Heap lacks global order for branch pruning |
| Traverse entire heap | O(n) | O(1) if iterated directly | Scan array |

**Note:** If an operation triggers array reallocation in a dynamic array, the cost of that specific append can be large; `push` is typically treated as O(log n) for heapify work plus amortized O(1) append cost.

## 10. Building a Heap from an Existing Array

Suppose we have an arbitrary array:

~~~text
[9, 4, 7, 1, 6, 2]
~~~

We want to turn it into a min-heap. Two common approaches exist:

1. Create an empty heap and push elements one by one.
2. Place all elements in the array and **heapify bottom-up**.

The first approach takes O(n log n). The second takes only O(n).

### 10.1. Which Nodes Need Sift-Down?

In a 0-based array heap:

- Nodes at indices `n//2` through `n−1` are leaves.
- Leaves have no children so they already satisfy the heap invariant.
- The last internal node that can have children is `n//2 − 1`.

Thus, start at `n//2 − 1` and move backward to 0, calling sift-down on each node:

~~~python
def build_min_heap(data):
    for index in range(len(data) // 2 - 1, -1, -1):
        sift_down_min(data, index)
    return data
~~~

### 10.2. Trace Example

Initially:

~~~text
index:  0  1  2  3  4  5
data:  [9, 4, 7, 1, 6, 2]
~~~

Sift-down from index 2:

~~~text
          9
        /   \
       4     2
      / \   /
     1   6 7
~~~

The array is now `[9, 4, 2, 1, 6, 7]`.

Next sift-down index 1:

~~~text
          9
        /   \
       1     2
      / \   /
     4   6 7
~~~

The array is now `[9, 1, 2, 4, 6, 7]`.

Finally sift-down the root:

~~~text
          1
        /   \
       4     2
      / \   /
     9   6 7
~~~

Resulting array:

~~~text
[1, 4, 2, 9, 6, 7]
~~~

This is a valid min-heap. It is not an ascending sorted array.

### 10.3. Why Must We Go Bottom-Up?

When processing a node, we need to assume its left and right subtrees are already heaps. Going from the lowest internal nodes up to the root ensures:

- Leaves are valid from the start.
- Parents near leaves are sifted down once their subtrees are valid.
- By the time we reach the root, both of the root's subtrees are already heaps.

Hence after processing the root, the entire tree satisfies the invariant.

### 10.4. Proving Build-Heap Is O(n)

A naive analysis might mistakenly claim there are O(n) nodes, each sift-down takes O(log n), so build-heap is O(n log n). That bound is correct but too loose.

Key insight: **not every node can move down log n levels**.

- Nearly half the nodes are leaves: zero sift-down work.
- Roughly a quarter of the nodes have height at most 1.
- Roughly an eighth of the nodes have height at most 2.
- The number of nodes at height h shrinks exponentially.

The number of nodes with height at least h is bounded by O(n/2^h). The sift-down work for a node of height h is O(h). Total work:

~~~text
T(n) <= O(n) * Σ(h / 2^h)
       for h = 1..∞
~~~

The series Σ(h/2^h) converges to a constant. Therefore:

~~~text
T(n) = O(n)
~~~

This explains why **bottom-up build-heap is O(n)** even though an individual sift-down can be O(log n).

## 11. Complete Python Heap Class

We can use a single class for both min-heap and max-heap. Parameter `is_min=True` selects a min-heap; `False` selects a max-heap. Elements must support comparison with `<`.

~~~python
class BinaryHeap:
    def __init__(self, items=(), is_min=True):
        self._data = list(items)
        self._is_min = is_min
        self._heapify()

    def __len__(self):
        return len(self._data)

    def __bool__(self):
        return bool(self._data)

    def _before(self, a, b):
        """True if a should come before b in this heap."""
        if self._is_min:
            return a < b
        return b < a

    def _heapify(self):
        for index in range(len(self._data) // 2 - 1, -1, -1):
            self._sift_down(index)

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if not self._before(
                self._data[index], self._data[parent]
            ):
                break

            self._data[index], self._data[parent] = (
                self._data[parent], self._data[index]
            )
            index = parent

    def _sift_down(self, index):
        n = len(self._data)

        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            best = index

            if (left < n and self._before(
                    self._data[left], self._data[best])):
                best = left

            if (right < n and self._before(
                    self._data[right], self._data[best])):
                best = right

            if best == index:
                return

            self._data[index], self._data[best] = (
                self._data[best], self._data[index]
            )
            index = best

    def peek(self):
        if not self._data:
            raise IndexError("peek from empty heap")
        return self._data[0]

    def push(self, value):
        self._data.append(value)
        self._sift_up(len(self._data) - 1)

    def pop(self):
        if not self._data:
            raise IndexError("pop from empty heap")

        result = self._data[0]
        last = self._data.pop()

        if self._data:
            self._data[0] = last
            self._sift_down(0)

        return result

    def is_valid(self):
        for child in range(1, len(self._data)):
            parent = (child - 1) // 2
            if self._before(
                self._data[child], self._data[parent]
            ):
                return False
        return True

    def to_list(self):
        """Return a copy of the internal array; not a sorted sequence."""
        return self._data.copy()
~~~

The constructor calls `list(items)`, creating an O(n) copy if given an existing array. The bottom-up heapify loop itself still runs in O(n) and uses O(1) auxiliary space beyond the array being transformed. If an existing list needs to be transformed in place, call a build-heap function directly on that list.

### 11.1. Using Min-Heap

~~~python
min_heap = BinaryHeap([9, 4, 7, 1, 6, 2])

assert min_heap.is_valid()
assert min_heap.peek() == 1

min_heap.push(0)
assert min_heap.peek() == 0

assert min_heap.pop() == 0
assert min_heap.pop() == 1
assert min_heap.is_valid()
~~~

### 11.2. Using Max-Heap

~~~python
max_heap = BinaryHeap([9, 4, 7, 1, 6, 2], is_min=False)

assert max_heap.is_valid()
assert max_heap.peek() == 9

max_heap.push(10)
assert max_heap.pop() == 10
assert max_heap.pop() == 9
assert max_heap.is_valid()
~~~

### 11.3. Why Does is_valid Check Every Child?

For a min-heap, the child-before-parent comparison holds only when a child is smaller than its parent. If that occurs, the invariant is violated. If no child precedes its parent, every parent–child edge is valid.

For a max-heap, this comparison is defined as child greater than parent, so the exact same check works symmetrically.

This function verifies the ordering invariant in O(n). It assumes the array already has complete-tree shape via index mapping; any Python list can be interpreted as a complete tree under this indexing scheme.

## 12. Heaps as Priority Queues

A **standard queue (FIFO)** takes the earliest-added element. A **priority queue** takes the element with the best priority according to the comparator, regardless of when it was added.

A min-heap is commonly used when a smaller priority key means it should be processed sooner:

~~~text
push((priority=8, task="A"))
push((priority=2, task="B"))
push((priority=5, task="C"))

pop() -> task B, priority 2
pop() -> task C, priority 5
pop() -> task A, priority 8
~~~

If a larger priority means more important, use a max-heap or invert the comparison direction.

### 12.1. Common API Contract

| Operation | Meaning | Complexity |
| --- | --- | --- |
| **insert(item, priority)** | Add an element | O(log n) |
| **peek()** | Inspect highest-priority element without removing it | O(1) |
| **extract() / pop()** | Retrieve and remove highest-priority element | O(log n) |
| **is_empty()** | Check if empty | O(1) |
| **build(items)** | Build queue from existing collection | O(n) bottom-up |

Function names differ across libraries, yet the data contract is similar.

### 12.2. Scheduling Example

Suppose a system receives:

| Job | Numeric Deadline | Arrival Time |
| --- | ---: | ---: |
| Backup | 8 | 09:00 |
| Payment | 2 | 09:01 |
| Send email | 5 | 09:02 |
| Alert | 1 | 09:03 |

If smaller deadlines must be processed first, a min-heap returns Alert (1), Payment (2), Send email (5), Backup (8). Arrival time does not determine order when priorities differ.

If two jobs share the same priority, a basic heap does not guarantee FIFO order between them. Add a tie-breaking rule if business requirements demand it.

## 13. Duplicate Priority Keys and Stability

A heap permits elements with the same key. The invariant uses **≤** or **≥**, not requiring all keys to be distinct.

Min-heap example:

~~~text
             2
           /   \
          2     4
         / \
        5   2
~~~

This is a valid heap. On equal comparisons, sift algorithms need not swap. However, if multiple elements share a priority, pop order among them is not guaranteed to be stable unless we add a secondary criterion.

### 13.1. Adding Sequence Numbers to Preserve FIFO on Priority Ties

In Python, tuples are compared left to right. We can store:

~~~python
from itertools import count


sequence = count()
queue = BinaryHeap()

def enqueue(priority, task):
    queue.push((priority, next(sequence), task))


enqueue(2, "task-A")
enqueue(1, "task-B")
enqueue(2, "task-C")

assert queue.pop()[2] == "task-B"
assert queue.pop()[2] == "task-A"
assert queue.pop()[2] == "task-C"
~~~

The increasing sequence number ensures the earlier task is extracted first on priority ties. Because `sequence` is unique, Python never needs to compare two `task` objects in the third field.

### 13.2. Max-Priority with FIFO Order on Ties

When using a min-heap to simulate max-priority, you can negate the priority:

~~~python
max_queue = BinaryHeap()
sequence = count()

def enqueue_max(priority, task):
    # This negation trick assumes priority is numeric.
    max_queue.push((-priority, next(sequence), task))
~~~

Larger original priorities become smaller negative numbers and are popped first. `sequence` still preserves FIFO order when priorities match.

### 13.3. Stability Is an Application Policy

Without `sequence`, two equal elements may swap relative positions across sift operations. That does not violate the heap property. Only add tie-breaking when the application requires stable, fair, or reproducible ordering.

## 14. Updating or Removing a Non-Root Element

A heap supports inserting new elements and extracting extrema most efficiently. Finding an arbitrary element by value usually takes O(n), because a heap lacks global ordering to branch left/right like a BST.

If the **index** of the element to update is already known:

- If the new priority is better than its parent in heap order, sift-up.
- If the new priority is worse than its children, sift-down.
- If neither violates order, no repair is needed.

~~~python
def update_at(heap, index, new_value):
    if index < 0 or index >= len(heap._data):
        raise IndexError("heap index out of range")

    heap._data[index] = new_value

    if index > 0:
        parent = (index - 1) // 2
        if heap._before(heap._data[index], heap._data[parent]):
            heap._sift_up(index)
            return

    heap._sift_down(index)
~~~

The snippet above uses internal methods of the `BinaryHeap` class from section 11 to preserve the min/max comparator. In a real library, expose a public `update_priority` method and avoid letting callers mutate the internal array directly.

### 14.1. Why Do We Need the Index?

If we must scan the array first to find the element, the search step alone takes O(n). Repairing the heap in O(log n) afterward does not reduce total cost to O(log n).

Some implementations maintain a **map from element ID to index** to support updates/removals by ID. Whenever two elements swap in the heap, the map must also be updated. This auxiliary structure increases memory usage and implementation complexity.

### 14.2. Lazy Deletion

Another strategy avoids modifying the heap directly:

1. Mark the old record invalid in a map.
2. Push the new version into the heap.
3. On pop, skip stale elements until a valid one is found.

This approach is simpler in some applications, but the heap can accumulate stale records. A rebuild/compaction policy is needed when stale entries grow too numerous.

## 15. What Are the Limitations of a Heap?

### 15.1. No Fast Arbitrary Search Like a BST

In a min-heap, to search for key 42:

- If the root is greater than 42, you can conclude 42 does not exist.
- If the root is smaller than 42, you cannot tell which branch holds 42; either branch may contain it.

In general, finding an arbitrary value takes O(n).

### 15.2. Cannot Traverse in Sorted Order Simply by Iterating the Array

A heap's internal array is not sorted. To obtain all keys in sorted order, you can:

- Pop repeatedly from a copy of the heap: O(n log n).
- Use heapsort: O(n log n), with an appropriate in-place implementation.
- Choose an ordered structure if range queries and ascending traversal are primary needs.

### 15.3. Mutating Priority Directly Can Break the Heap

If an element in the heap is a mutable object and its priority is modified externally, the heap does not automatically know to re-sift. After changing the priority, the invariant can break.

Solutions:

- Do not mutate comparison keys while an element resides in the heap.
- Use an `update_priority` API with an index/handle and repair.
- Use lazy deletion with new versions.

### 15.4. No Ordering Guarantee Among Equal Elements

A heap only guarantees that an element with the best priority key sits at the root. Relative order among tied elements must be added by the application if it matters.

## 16. Choosing Min-Heap, Max-Heap, or Another Structure?

| Requirement | Suitable Choice | Reason |
| --- | --- | --- |
| Repeatedly extract smallest element | Min-heap | Min always at root |
| Repeatedly extract largest element | Max-heap | Max always at root |
| Maintain job schedule by deadline | Min-heap | Earliest deadline extracted first |
| Always process highest score/rank | Max-heap | Largest score at root |
| Frequent arbitrary key lookup | Hash map or BST | Heap does not support fast arbitrary lookup |
| Traverse all keys in order | Balanced BST or sorted array | Has global ordering structure |
| Frequent access to both min and max | Min-max heap or two synchronized heaps | A standard binary heap places only one extremum at root |

If you only need the extremum once from static data, an O(n) scan can avoid building a heap. A heap shines when there are many insertions/extractions or when priorities change over time.

## 17. Heap Sort: Using a Heap to Sort

Heaps can also be used for sorting:

1. Build a min-heap from n elements in O(n).
2. Pop n times, extracting the smallest element each time in O(log n).
3. The sequence of popped items forms ascending order.

Total time:

~~~text
O(n) + n * O(log n) = O(n log n)
~~~

If the original heap is preserved and output written to a new array, an extra O(n) space is needed for the result. **In-place heapsort** typically uses a max-heap: build a max-heap, swap the root with the last element of the unsorted region, shrink heap size, and sift-down the root. Repeating places the largest elements at the end of the array, yielding ascending order.

### 17.1. Why Isn't Heap Sort Just Reading the Heap Array?

A heap array enforces only parent–child order. Reading sequentially from left to right gives no guarantee of ascending or descending order. To sort, you must repeatedly extract or run the heapsort procedure.

## 18. Testing Heaps via Invariants

A good test suite should check both **observable outputs** and **invariants after every operation**.

### 18.1. Checking a Min-Heap

~~~python
def assert_min_heap(data):
    for child in range(1, len(data)):
        parent = (child - 1) // 2
        assert data[parent] <= data[child]
~~~

### 18.2. Checking a Max-Heap

~~~python
def assert_max_heap(data):
    for child in range(1, len(data)):
        parent = (child - 1) // 2
        assert data[parent] >= data[child]
~~~

### 18.3. Checking Pop Order

~~~python
values = [9, 4, 7, 1, 6, 2]

min_heap = BinaryHeap(values)
min_output = [min_heap.pop() for _ in range(len(min_heap))]
assert min_output == sorted(values)

max_heap = BinaryHeap(values, is_min=False)
max_output = [max_heap.pop() for _ in range(len(max_heap))]
assert max_output == sorted(values, reverse=True)
~~~

### 18.4. Edge Cases

~~~python
empty = BinaryHeap()
assert len(empty) == 0
assert empty.is_valid()

single = BinaryHeap([5])
assert single.peek() == 5
assert single.pop() == 5
assert len(single) == 0

duplicates = BinaryHeap([4, 1, 1, 3, 1])
assert duplicates.is_valid()
assert [duplicates.pop() for _ in range(len(duplicates))] == [
    1, 1, 1, 3, 4
]
~~~

Additional tests to include:

- Only a single left child on the last level.
- Input already forming a heap.
- Input fully sorted ascending or descending.
- Many equal values.
- Pushing then popping must return newly added elements in priority order.
- Build-heap must yield the same pop order as pushing elements individually.

## 19. Common Mistakes

1. **Confusing a heap with a sorted array:** A heap only maintains parent–child relationships, not global order.
2. **Checking only the root:** The root is an extremum, yet all other nodes must still satisfy the invariant with their parents.
3. **Forgetting the complete-tree condition:** A binary heap must fill the last level from left to right.
4. **Mixing up index formulas:** With 0-based indexing, left child is `2i+1` and right child is `2i+2`.
5. **Wrong sift-up direction:** Min-heap swaps when child < parent; max-heap swaps when child > parent.
6. **Picking the wrong child in sift-down:** Min-heap must pick the smaller child; max-heap must pick the larger child.
7. **Swapping root with an arbitrary child:** This can still violate the relationship with the remaining child.
8. **Not handling an empty heap:** `peek`/`pop` need a clear contract, such as raising `IndexError`.
9. **Forgetting the single-element case on pop:** Do not access the root after the array becomes empty.
10. **Building a heap by sifting top-down from the root:** When subtrees are not yet heaps, sift-down's precondition fails.
11. **Thinking build-heap is O(n log n):** That upper bound is valid but loose; bottom-up is actually O(n).
12. **Searching an arbitrary element as in a BST:** A heap has no global left/right ordering.
13. **Assuming tied elements pop in FIFO order:** Add a sequence or tie-break if needed.
14. **Mutating priority externally without repairing:** Changing comparison keys can break invariants.
15. **Forgetting to update index map on swap:** When using an `ID → index` map, every swap must update the map.

## 20. Self-Check

**Question 1.** What two invariants must a binary heap satisfy?

**Question 2.** State the ordering invariant of a min-heap and a max-heap.

**Question 3.** Why is a heap said to have a partial order?

**Question 4.** Is the array `[1, 4, 2, 9, 6, 7, 3]` a min-heap? Why?

**Question 5.** For index i in a 0-based array, what are the formulas for parent, left, and right?

**Question 6.** Why must the second-smallest element of a min-heap be among the direct children of the root?

**Question 7.** Where does `push` into a min-heap append, and what does it do afterward?

**Question 8.** When popping the minimum, why move the last element to the root?

**Question 9.** During min-heap sift-down, why must we pick the smaller child?

**Question 10.** Why do sift-up and sift-down take O(log n) time?

**Question 11.** Why is bottom-up build-heap O(n) instead of O(n log n)?

**Question 12.** When searching for an arbitrary value in a heap, what is the worst-case complexity?

**Question 13.** Does a heap automatically guarantee FIFO order between two elements of equal priority?

**Question 14.** How do you preserve FIFO order on equal priorities in Python?

**Question 15.** If the priority of an object inside a heap is mutated directly, what can happen?

**Question 16.** When should you choose a balanced BST over a heap?

<details>
<summary>Answer Hints</summary>

1. Complete binary tree shape and parent–child order invariant.
2. Min-heap: parent ≤ child. Max-heap: parent ≥ child.
3. Ordering is enforced only between parent and child (and transitively ancestors/descendants); two different branches are not ordered relative to each other.
4. Yes. 1 ≤ 4,2; 4 ≤ 9,6; 2 ≤ 7,3.
5. `parent=(i−1)//2` if `i>0`; `left=2i+1`; `right=2i+2`.
6. Any deeper node has one of the root's two children as an ancestor and cannot be smaller than that ancestor.
7. Append to the end of the array to preserve complete-tree shape, then sift-up.
8. Removing the last element preserves complete tree shape; moving it to the root and sifting down restores order.
9. Swapping with the larger child can leave the new parent larger than the smaller sibling, keeping the heap invalid.
10. Each moves up or down at most the height of a complete tree, O(log n).
11. Most nodes sit near the leaves and can move down very few levels; the sum `Σ(h/2^h)` converges, giving O(n) total work.
12. O(n) in the worst case because there is no global order to prune branches.
13. No. A heap does not guarantee stability among equal-priority items.
14. Add an increasing sequence to the tuple `(priority, sequence, payload)`.
15. The invariant can break; an update API with re-sifting or lazy deletion is required.
16. When you need efficient arbitrary key search, ordered traversal, range queries, or predecessor/successor queries.

</details>

## Key Takeaways

A **binary heap** has two invariants: **complete binary tree** shape and **partial order** between parent and child. A min-heap puts the smallest key at the root with `parent ≤ child`; a max-heap puts the largest key at the root with `parent ≥ child`. Sibling branches are not globally ordered, so a heap is not a BST and searching an arbitrary value can take O(n).

Heaps are typically stored in 0-based arrays: `parent=(i−1)//2`, `left=2i+1`, `right=2i+2`. Push uses sift-up; pop replaces the root with the last element and sifts down; peek is O(1), and push/pop are O(log n). Building a heap bottom-up from internal nodes in reverse order is **O(n)** because most nodes are near the leaves. Use min-heaps/max-heaps for priority queues when repeatedly extracting an extremum; add a sequence number if FIFO on equal priorities is needed.
