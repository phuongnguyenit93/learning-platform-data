# Extracting the Highest-Priority Element via Sift-Down

In a **binary heap**, the highest-priority element always resides at the root. In a min-heap, that is the smallest element; in a max-heap, that is the largest element. When extracting this element, we must restore the heap structure: move the last element of the array to the root and **sift down** (*sift-down*, also called heapify-down) until the ordering invariant is restored.

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will explore array representation of heaps, the extract-root operation, choosing the right higher-priority child, proving the loop invariant, implementing in Python using both swapping and the "hole" method, analyzing complexity, handling equal-priority ties, and edge cases. The focus is understanding why **sifting down a single path from the root** suffices to restore the heap after extracting the highest-priority element.

## 1. What Is a Heap Used For?

A **heap** is a complete binary tree satisfying a priority relationship between parent and child. Heaps are commonly used to implement a **priority queue**: elements are removed by priority rather than arrival order.

For example, a task-processing system may prioritize:

- The event with the earliest timestamp.
- The job with the highest urgency level.
- The path with the smallest tentative total cost in a graph algorithm.
- The largest or smallest elements in a data stream.

In a **min-heap**, the smallest element is always at the root. In a **max-heap**, the largest element is at the root.

~~~text
Min-heap:                     Max-heap:

        2                           90
       / \                         /  \
      5   4                       70  80
     / \                         / \
    9   7                       20  30

Root is smallest.              Root is largest.
~~~

A heap **is not** a binary search tree. We only know the parent–child relationship; there is no rule that every key on the left is smaller than every key on the right. Consequently, a heap excels at retrieving the highest-priority element, not searching for an arbitrary key along an ordered path like a BST.

## 2. Two Heap Invariants

A binary heap must preserve two independent conditions:

1. **Complete shape:** every level except possibly the last is full; the last level is filled from left to right.
2. **Heap invariant:** a parent has priority at least as high as each of its children.

For a min-heap:

\[
key(parent)\le key(child)
\]

For a max-heap:

\[
key(parent)\ge key(child)
\]

In these formulas, equality is allowed. Two elements with the same key may occupy different positions as long as parent–child relationships hold.

**Complete shape** gives the heap O(log n) height. **Order invariant** keeps the highest-priority element at the root. When extracting the root, we must maintain both conditions.

## 3. Array Representation of a Binary Heap

Because a complete tree has no gaps between nodes, we store nodes level by level in an array:

~~~text
Heap:

             2
           /   \
          5     4
         / \   /
        9   7  8

Level-order array:
index:  0  1  2  3  4  5
value: [2, 5, 4, 9, 7, 8]
~~~

With 0-based indexing, at position i:

| Relationship | Formula |
| --- | --- |
| Parent | (i − 1) // 2, if i > 0 |
| Left child | 2i + 1 |
| Right child | 2i + 2 |

A node has a left child when 2*i + 1 < n; it has a right child when 2*i + 2 < n, where n is the current number of elements.

We do not need to store left/right pointers. Array indices already determine parent and child positions, making swaps in a heap direct.

## 4. Why Does Extracting the Root Require Sift-Down?

Consider the min-heap:

~~~text
             2
           /   \
          5     4
         / \   /
        9   7  8

Array: [2, 5, 4, 9, 7, 8]
~~~

We want to extract 2:

1. Save the root to return.
2. Remove the last element (8) from the array.
3. Place 8 at the root position.
4. The root may violate the heap invariant because 8 is larger than children 5 and 4.
5. Push 8 downward to bring higher-priority elements up first.

~~~text
After moving 8 to the root:

             8
           /   \
          5     4
         / \
        9   7

Not yet a min-heap because 8 > 4 and 8 > 5.
~~~

We cannot delete the root and shift the entire array like a list, because doing so takes O(n) and breaks parent/child index relationships. Replacing with the last element preserves complete shape; we only need to repair the ordering invariant along a downward path from the root.

## 5. Which Child to Pick When Sifting Down?

In a min-heap, if the current node violates order with one or both children, we must swap with the **smaller child** (the higher-priority child).

~~~text
             8
           /   \
          5     4

Pick 4, not 5.
~~~

If we swapped 8 with 5, we would get:

~~~text
             5
           /   \
          8     4
~~~

The heap would still be invalid because 5 > 4. Thus, picking the smaller child is necessary so that after a swap, the promoted node does not violate order with the remaining sibling.

For a max-heap, the rule is symmetric: pick the **larger child**. The general rule is to select **the child with the highest priority among existing children**, and compare it against the parent being sifted down.

If there is only one child (typically a left child on the last level), we still inspect that single child. Never assume two children always exist.

## 6. Tracing an Extract-Min

Starting from array:

~~~text
[2, 5, 4, 9, 7, 8]
~~~

Extract 2, move 8 to the front:

~~~text
[8, 5, 4, 9, 7]
~~~

**Step 1:** the two children of position 0 are 5 and 4. Pick 4 and swap:

~~~text
[4, 5, 8, 9, 7]
~~~

**Step 2:** position 2 currently has no children in the heap (index 5 is outside the heap since n = 5). No child has higher priority than 8, stop.

Heap after extracting 2:

~~~text
             4
           /   \
          5     8
         / \
        9   7

Array: [4, 5, 8, 9, 7]
~~~

The new smallest element is 4 and the min-heap invariant is restored.

## 7. Sift-Down Algorithm via Swapping

We use `sift_down(heap, i)` to repair the subtree rooted at i, assuming i's subtrees are already heaps:

~~~text
sift_down(heap, i, n):
    while i has a left child:
        child = left child

        if right child exists and right child has higher priority than left child:
            child = right child

        if heap[i] already has priority at least as high as heap[child]:
            stop

        swap heap[i] with heap[child]
        i = child
~~~

In a min-heap, "higher priority" means smaller value. In a max-heap, "higher priority" means larger value.

### Python Implementation for Min-Heap

~~~python
def sift_down_min(heap, start=0):
    n = len(heap)
    i = start

    while True:
        left = 2 * i + 1
        right = left + 1

        if left >= n:
            break

        best = left
        if right < n and heap[right] < heap[left]:
            best = right

        if heap[i] <= heap[best]:
            break

        heap[i], heap[best] = heap[best], heap[i]
        i = best


heap = [8, 5, 4, 9, 7]
sift_down_min(heap)
assert heap == [4, 5, 8, 9, 7]
~~~

In this example, the initial array violates order only at the root; the two subtrees below positions 1 and 2 are already min-heaps. The function pushes the root element down to its proper position.

## 8. Complete Extract-Min Implementation

Operation to extract the smallest element:

~~~python
def extract_min(heap):
    if not heap:
        raise IndexError("extract_min from empty heap")

    minimum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        sift_down_min(heap, 0)

    return minimum


heap = [2, 5, 4, 9, 7, 8]
assert extract_min(heap) == 2
assert heap == [4, 5, 8, 9, 7]
assert extract_min(heap) == 4
~~~

**Why does this handle a single-element heap properly?** If the heap has only one element, `pop()` removes it and leaves the array empty. The check for remaining elements does not execute because there is no root left to repair. The saved value in `minimum` is still returned properly.

The function above modifies the array in place. If the original heap must be preserved, copy the data before calling or expose an API that operates on a copy.

## 9. Sifting Down with the "Hole" Method

Swapping at every level writes to two array slots: parent and child. We can reduce writes by **holding the element being sifted down in a temporary variable**, treating the current position as a "hole".

For a min-heap:

1. Save `item = heap[i]`.
2. Find the smaller child.
3. If that child is smaller than `item`, copy the child up into the hole.
4. Move the hole down to the child's position.
5. Repeat; finally place `item` into the final hole.

~~~text
Initial:
             8
           /   \
          5     4

Hold item = 8; hole at root.

Copy 4 up to root:
             4
           /   \
          5    (hole)

No child better than 8 at the new hole position.
Place 8 into the hole:
             4
           /   \
          5     8
~~~

### Python Code

~~~python
def sift_down_min_hole(heap, start=0):
    n = len(heap)
    item = heap[start]
    i = start

    while True:
        left = 2 * i + 1
        if left >= n:
            break

        right = left + 1
        best = left
        if right < n and heap[right] < heap[left]:
            best = right

        if item <= heap[best]:
            break

        heap[i] = heap[best]
        i = best

    heap[i] = item


def extract_min_hole(heap):
    if not heap:
        raise IndexError("extract_min from empty heap")

    minimum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        sift_down_min_hole(heap, 0)

    return minimum
~~~

When calling `sift_down_min_hole`, the heap must contain at least one element; the extract function enforces this before calling it. The "hole" method still picks the better child of the two, yet copies each child up once and writes `item` once at the end of the path.

## 10. Why Can't We Pick an Arbitrary Child?

Consider a min-heap with root 8, left child 4, and right child 5:

~~~text
             8
           /   \
          4     5
~~~

If we pick right child 5 to swap:

~~~text
             5
           /   \
          4     8
~~~

The invariant is still broken because 5 > 4. If we pick left child 4:

~~~text
             4
           /   \
          8     5
~~~

The new root is 4, smaller than both children. We only need to continue repairing the subtree containing 8. Thus **choosing the higher-priority child** both guarantees the relationship at the new position and confines any remaining violation to a single branch.

For a max-heap, choosing the smaller child instead of the larger child could leave a child larger than the new parent. The child-selection rule must match the heap comparator.

## 11. Loop Invariant of Sift-Down

Consider a min-heap using swapping. Before each iteration:

1. The subtrees below both children of position i are **valid min-heaps**.
2. Every parent–child relationship outside the path from the starting position to i remains valid.
3. Any remaining violation can exist only between the element at i and one of its direct children.
4. Any promoted element was the smallest among the available children.

At a step:

- If `heap[i] <= heap[best]`, since `best` is the smallest child, `heap[i]` is less than or equal to every child. Position i is valid and we can stop.
- If `heap[i] > heap[best]`, swap i with `best`. The smaller node moves up so the relationship at i is restored; the larger element moves down to `best`, and only that position can still violate order with its children.

Each step moves i down one level. When i has no children, or the element is less than or equal to the highest-priority child, no violations remain. Thus upon termination, the entire subtree rooted at the original start is a min-heap.

For the hole method, the reasoning is analogous: each time the better child is copied into the hole, the filled slot becomes valid; the new hole is the only slot that might need repair. Finally `item` is placed at a slot no larger than the best child, restoring the invariant.

## 12. Why Is Sifting Down a Single Path Enough?

When extracting the root:

- The child nodes and all of their descendants retain their previous heap relationships.
- The last element is moved to the root.
- Only the relationships between the new root element and its two subtrees can be wrong.

When swapping it with the higher-priority child, the other subtree is untouched. The chosen subtree remains internally a valid heap; the old parent moves down and can violate order only with children at its new position.

Hence each repair step creates at most **one next violating position**, never two independent subtrees needing repair. The path continues down a single branch until termination.

This is why sift-down runs in time proportional to **tree height O(log n)** instead of scanning all n elements.

## 13. Sift-Down for Max-Heap

A max-heap only flips the comparison relationships:

- Pick the larger child.
- If the parent is greater than or equal to the largest child, stop.
- If the parent is smaller, swap/move the largest child up.

~~~python
def sift_down_max(heap, start=0):
    n = len(heap)
    i = start

    while True:
        left = 2 * i + 1
        right = left + 1

        if left >= n:
            break

        best = left
        if right < n and heap[right] > heap[left]:
            best = right

        if heap[i] >= heap[best]:
            break

        heap[i], heap[best] = heap[best], heap[i]
        i = best


def extract_max(heap):
    if not heap:
        raise IndexError("extract_max from empty heap")

    maximum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        sift_down_max(heap)

    return maximum


heap = [90, 70, 80, 20, 30, 60]
assert extract_max(heap) == 90
assert heap[0] == 80
~~~

Avoid duplicating min/max versions and tweaking scattered comparisons while forgetting to update a stopping check or child selection. A comparator centralizes priority logic in one place and lowers the risk of discrepancies between versions.

## 14. Generic Implementation with a Priority Comparator

Define `higher(a, b)` returning True if `a` has higher priority than `b`. For a min-heap, `higher(a, b)` is `a < b`; for a max-heap, `a > b`.

~~~python
def sift_down(heap, start, higher):
    n = len(heap)
    item = heap[start]
    i = start

    while True:
        left = 2 * i + 1
        if left >= n:
            break

        right = left + 1
        best = left

        if right < n and higher(heap[right], heap[left]):
            best = right

        if not higher(heap[best], item):
            break

        heap[i] = heap[best]
        i = best

    heap[i] = item
~~~

Example:

~~~python
min_higher = lambda a, b: a < b
max_higher = lambda a, b: a > b

min_values = [8, 5, 4, 9, 7]
sift_down(min_values, 0, min_higher)
assert min_values[0] == 4

max_values = [20, 70, 60, 10, 30]
sift_down(max_values, 0, max_higher)
assert max_values[0] == 70
~~~

The comparator must produce a consistent priority ordering. If `higher(a,b)` and `higher(b,a)` are both true, or if comparison outcomes change while an element sits in the heap, the heap invariant is no longer well defined.

## 15. Extracting the Highest-Priority Element in a Priority Queue

A priority queue provides an abstract interface:

| Operation | Meaning | Binary heap |
| --- | --- | --- |
| push/insert | Add an element | O(log n) |
| peek/top | Inspect highest-priority element without removal | O(1) |
| pop/extract | Retrieve and remove highest-priority element | O(log n) |
| is_empty | Check if empty | O(1) |
| size | Number of elements | O(1) if counter stored or array length queried |

Extracting the highest-priority element is often called `pop`, `extract_min`, or `extract_max` depending on heap kind. Both follow the same sequence: **save root → pop last element → replace root → sift-down**.

~~~python
class MinPriorityQueue:
    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def is_empty(self):
        return not self.data

    def peek(self):
        if not self.data:
            raise IndexError("peek from empty priority queue")
        return self.data[0]

    def push(self, item):
        self.data.append(item)
        i = len(self.data) - 1
        while i > 0:
            parent = (i - 1) // 2
            if self.data[parent] <= self.data[i]:
                break
            self.data[parent], self.data[i] = (
                self.data[i], self.data[parent]
            )
            i = parent

    def pop(self):
        return extract_min(self.data)
~~~

In this example class, `extract_min` is the function from section 8 and mutates the `data` array directly. `push` uses sift-up to insert; `pop` uses sift-down to extract the root.

## 16. Elements with Equal Priority and Stability

A standard heap **does not guarantee stability**. If two elements share the same priority, the heap may extract the later-arrived element before the earlier one, depending on layout and swaps.

If arrival order must be preserved on equal priorities, add an increasing **sequence number**:

~~~python
from dataclasses import dataclass


@dataclass
class Entry:
    priority: int
    sequence: int
    payload: object


def entry_higher(a, b):
    if a.priority != b.priority:
        return a.priority < b.priority
    return a.sequence < b.sequence
~~~

In a min-priority queue, smaller priority is extracted first; on ties, smaller sequence (inserted earlier) is extracted first. Comparisons check only priority then sequence, never payload.

Another design stores `(priority, sequence, payload)` tuples and ensures comparison stops at `sequence` before touching `payload`. A unique sequence prevents errors when payloads are not comparable.

## 17. Time and Space Costs

For a binary heap with n elements, the height of the complete tree is O(log n).

In extract:

1. Read root: O(1).
2. Pop last array element: amortized O(1).
3. Assign last element to root: O(1).
4. Sift-down along at most one root-to-leaf path: O(log n).

Therefore:

| Operation | Time |
| --- | --- |
| Peek root | O(1) |
| Read root without modifying heap | O(1) to read |
| Extract-min/extract-max | **O(log n)** worst-case |
| Single sift-down step | O(1) |
| Full sift-down | O(log n) |

In-place sift-down uses only a few temporary variables without allocating an auxiliary structure proportional to n, so **auxiliary space is O(1)**. Returning the element to the caller is part of the API output rather than auxiliary algorithm storage.

Extracting n elements consecutively takes **O(n log n)** total. That is why heapsort produces sorted order via repeated extraction, though heapsort can sort in place in an appropriate variant.

## 18. Heapifying an Entire Array and Repeated Extraction

Given an array that is not yet a heap, we can build a heap using **bottom-up heapify**:

~~~python
def build_min_heap(values):
    heap = list(values)
    # Last internal node is (n // 2) - 1.
    for i in range(len(heap) // 2 - 1, -1, -1):
        sift_down_min_hole(heap, i)
    return heap


heap = build_min_heap([9, 4, 7, 1, 3, 6, 2])
assert heap[0] == 1
~~~

Bottom-up heapify takes **O(n)** time, not O(n log n). Intuition: most nodes lie near the leaves and can move down very few levels; only a few nodes near the root need deep sift-downs.

If all n elements are then extracted, that costs an additional O(n log n). Heapify and extraction are two distinct phases:

- **Build heap:** O(n).
- **Extract all by priority:** O(n log n).

## 19. Testing and Common Mistakes

### Essential Test Cases

~~~python
# Empty.
empty = []
try:
    extract_min(empty)
except IndexError:
    pass
else:
    raise AssertionError("Should raise on empty heap extract")

# Single element.
one = [42]
assert extract_min(one) == 42
assert one == []

# Two elements.
two = [2, 5]
assert extract_min(two) == 2
assert two == [5]

# Multiple elements.
values = [9, 4, 7, 1, 3, 6, 2]
heap = build_min_heap(values)
ordered = [extract_min(heap) for _ in range(len(heap))]
assert ordered == sorted(values)

# Equal keys.
duplicates = build_min_heap([4, 2, 2, 7, 2, 4])
ordered = [extract_min(duplicates) for _ in range(len(duplicates))]
assert ordered == [2, 2, 2, 4, 4, 7]
~~~

The test snippet above illustrates usage; when placed in an executable file, `sift_down_min_hole`, `extract_min`, and `build_min_heap` must be defined beforehand.

### Common Mistakes Table

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Replacing root with an arbitrary element | Can break complete shape and multiple heap relations | Use the last element of the array |
| Forgetting to shrink size before sift-down | Treats old last element as a child still in heap | Pop last first, use new n |
| Always picking left child | May leave right child higher priority than new parent | Pick the higher-priority child among existing children |
| Assuming two children always exist | Out-of-bounds access on last level | Check `left` and `right` separately |
| Wrong comparison direction in max-heap | Sifts elements in min order | Comparator must match heap type |
| Stopping when parent beats only one child | Other child may outrank parent | Compare against best child |
| Using wrong indices for 0-based array | Miscomputed parent/child relations | `left = 2*i+1`, `right = 2*i+2` |
| Forgetting single-element heap case | Writes root into empty array or index error | Only replace root and sift-down if array remains non-empty |
| Assuming heap maintains total order | Arbitrary key lookup is inefficient | Remember heap guarantees only parent–child order |
| Assuming equal-priority items are FIFO | Unstable output | Add sequence number |
| Mutating an element's priority in place | Heap may lose its invariant | Update via supported API or remove/re-insert |
| Sorting after every insert | Costs O(n log n) per insert or worse | Use O(log n) push, O(log n) extract |

### Self-Check Questions

1. Why can a binary heap be stored in an array without left/right pointers?
2. Given index i in a 0-based array, what are the formulas for left child, right child, and parent?
3. Why does extract-root replace the root with the last element?
4. In a min-heap, why must we pick the smaller child before swapping?
5. If a node has only a left child, how does sift-down handle it?
6. State the loop invariant of sift-down and explain why only one branch can still violate order.
7. How does the hole method differ from the swap method in number of array writes?
8. How does a max-heap change child selection and stopping conditions?
9. Why is extract O(log n), whereas peek is only O(1)?
10. Why can bottom-up heapify run in O(n)?
11. Is a heap stable when two elements share the same priority? How do you preserve FIFO on ties?
12. If an element in the middle of a heap has its priority modified without repairing the structure, what can happen?
13. What is the total cost of extracting all n elements?

## 20. Extraction Workflow and Key Takeaways

When implementing highest-priority extraction:

1. **Determine heap kind:** min-heap, max-heap, or custom priority comparator.
2. **Check empty state:** specify whether API raises an error or returns a sentinel when empty.
3. **Save root:** this is the element to return.
4. **Pop last element:** maintains complete tree shape.
5. **If heap remains non-empty:** place the last element at the root.
6. **Sift-down:** choose the higher-priority child, compare with the sifting item, and follow a single branch.
7. **Stop on proper condition:** item has priority at least as high as best child, or no children remain.
8. **Verify invariants:** every parent has priority at least as high as its children; element count decreased by one.

**Key takeaway:** extracting the highest-priority element in a binary heap consists of **save root → pop last element → move last element to root → sift down**. In a min-heap, pick the smaller child; in a max-heap, pick the larger child. Each step moves any violation down one level, so sift-down takes **O(log n) time and O(1) auxiliary space**. A heap guarantees only parent–child ordering rather than full sorted order; if FIFO among equal-priority items is required, add a sequence number to the comparison key.
