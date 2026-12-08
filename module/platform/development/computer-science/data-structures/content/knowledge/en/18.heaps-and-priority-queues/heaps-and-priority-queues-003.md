# Array-Backed Binary Heaps and Index-Based Parent–Child Relationships

A **binary heap** is a binary tree with two defining properties: the tree is always **complete** (*complete binary tree*), and its keys obey the **heap-order property**. Because of its complete shape, we do not need to store left/right pointers for each node. By placing nodes into an array in *level order*, parent–child relationships are computed directly from array indices.

Heaps are commonly used to implement a **priority queue**: retrieving the highest- or lowest-priority element quickly. In a min-heap, the smallest element is at the root; in a max-heap, the largest element is at the root. A heap does not sort the entire array — it only guarantees ordering between parents and children.

This lesson belongs to the **Heaps and Priority Queues** chapter of the data structures module. We will derive the index formulas for both 0-based and 1-based arrays, understand why they work, implement push/pop/heapify, and analyze time and space complexity.

## Learning Objectives

After this lesson, you can:

- Explain why a binary heap can be stored in an array without left/right pointers.
- Distinguish **tree completeness** from the **heap-order invariant**.
- Compute parent, left-child, and right-child indices using 0-based and 1-based formulas.
- Identify which nodes are internal nodes, which are leaves, and when a child does not exist.
- Trace insertion via **sift-up** and root extraction via **sift-down**.
- Explain why bottom-up heapify builds a heap from an arbitrary array in O(n).
- Analyze O(1), O(log n), and O(n) costs and distinguish heaps from BSTs and sorted arrays.

## 1. Two Invariants That Define a Binary Heap

A binary heap must simultaneously maintain two independent conditions.

### Shape Invariant: Complete Binary Tree

A complete binary tree satisfies:

- Every level before the last level is completely full.
- The last level may be incomplete, but nodes are filled **from left to right**.
- No node on the last level sits to the right of an empty position on the same level.

Complete example:

~~~text
          2
        /   \
       4     3
      / \   /
     9   7 5
~~~

Incomplete example:

~~~text
          2
        /   \
       4     3
        \   /
         7 5
~~~

The second tree has a gap at the left child of 4 while having a right child of 4 and a left child of 3; the last level is not filled contiguously from left to right.

### Order Invariant: Min-Heap or Max-Heap

For a **min-heap**, the key at a parent is no greater than the key at any child:

\[
key(parent)\le key(child).
\]

For a **max-heap**, the key at a parent is no less than the key at a child:

\[
key(parent)\ge key(child).
\]

Min-heap example:

~~~text
          2
        /   \
       4     3
      / \   /
     9   7 5
~~~

Max-heap example:

~~~text
          9
        /   \
       7     8
      / \   /
     2   4 3
~~~

**A complete tree is not necessarily a heap.** If a parent is smaller than a child yet another child violates the ordering, the structure may still be complete without being a min-heap. Conversely, a tree satisfying parent–child ordering with gaps between positions on the last level is not a binary heap by definition.

## 2. Why Can a Complete Tree Be Stored in an Array?

When a complete tree is traversed in level order from left to right, nodes appear contiguously with no skipped positions. We can store:

- The root at the first element.
- Both children of a node at positions determined by index arithmetic.
- The parent of a node at a position computed inversely from the child's index.

Example tree:

~~~text
          2
        /   \
       4     3
      / \   /
     9   7 5
~~~

Level-order array:

~~~text
Index:  0  1  2  3  4  5
Value: [2, 4, 3, 9, 7, 5]
~~~

Mapping diagram:

~~~mermaid
flowchart TD
    A["index 0: 2"] --> B["index 1: 4"]
    A --> C["index 2: 3"]
    B --> D["index 3: 9"]
    B --> E["index 4: 7"]
    C --> F["index 5: 5"]
~~~

There is no need to store the links shown in the diagram. They are inferred from array positions. If a tree is incomplete and we try to store it while skipping empty slots without another convention, simple index formulas no longer describe the structure accurately.

## 3. Index Formulas for 0-Based Arrays

Python and many languages use arrays starting at index 0. The root is at index 0.

For a node at index i:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor,\quad i>0
\]

\[
left(i)=2i+1
\]

\[
right(i)=2i+2.
\]

No parent exists when i=0. The left child exists when `2i+1<n`; the right child exists when `2i+2<n`, where n is the number of elements in the heap.

### Index Calculation Example

For array [2, 4, 3, 9, 7, 5]:

| i | Value | Parent index | Left index | Right index |
|---:|---:|---:|---:|---:|
| 0 | 2 | — | 1 | 2 |
| 1 | 4 | 0 | 3 | 4 |
| 2 | 3 | 0 | 5 | 6 (does not exist) |
| 3 | 9 | 1 | 7 (does not exist) | 8 (does not exist) |
| 4 | 7 | 1 | 9 (does not exist) | 10 (does not exist) |
| 5 | 5 | 2 | 11 (does not exist) | 12 (does not exist) |

Computed indices can exceed n−1; that does not mean the child exists. Always check bounds before accessing the array.

### Why Do the Formulas Work?

In a complete binary tree, the root has its two children in the next two positions if both exist. Every node on preceding levels has at most two children. When listed level by level from left to right, the two child positions of node i sit immediately after the child pairs of all nodes preceding it. Therefore their positions are `2*i+1` and `2*i+2`.

The parent formula is the inverse of the child formulas. For i>0, if i is a left child then i=2p+1; if a right child then i=2p+2. Both cases yield:

\[
p=\left\lfloor\frac{i-1}{2}\right\rfloor.
\]

## 4. Index Formulas for 1-Based Arrays

Some textbooks and implementations reserve index 0 as an unused slot and place the root at index 1. Then:

\[
parent(i)=\left\lfloor\frac{i}{2}\right\rfloor,\quad i>1
\]

\[
left(i)=2i,\qquad right(i)=2i+1.
\]

Same tree example:

~~~text
Index:  1  2  3  4  5  6
Value: [2, 4, 3, 9, 7, 5]
~~~

| i | Value | Parent | Left | Right |
|---:|---:|---:|---:|---:|
| 1 | 2 | — | 2 | 3 |
| 2 | 4 | 1 | 4 | 5 |
| 3 | 3 | 1 | 6 | 7 (does not exist) |
| 4 | 9 | 2 | 8 (does not exist) | 9 (does not exist) |
| 5 | 7 | 2 | 10 (does not exist) | 11 (does not exist) |
| 6 | 5 | 3 | 12 (does not exist) | 13 (does not exist) |

**Do not mix the two indexing schemes.** If code uses 0-based storage but applies 1-based formulas, parent–child relationships break immediately at the root.

### Comparison Table

| Relationship | 0-based | 1-based |
|---|---|---|
| Root | 0 | 1 |
| Parent of i | (i−1)//2, i>0 | i//2, i>1 |
| Left child | 2i+1 | 2i |
| Right child | 2i+2 | 2i+1 |
| First non-leaf node | 0 if n>1 | 1 if n>1 |
| First leaf node | n//2 | n//2 + 1 |

In the last row of the table, "first leaf node" counts the actual number of nodes n, excluding the unused index 0 in 1-based indexing. With 0-based indexing, leaves have indices from `n//2` to `n-1`; with 1-based indexing, leaves have indices from `n//2+1` to n.

## 5. Identifying Internal Nodes and Leaves by Index

In a 0-based heap with n elements:

- A node has at least one child when `2*i+1<n`.
- A node is a leaf when `2*i+1>=n`.
- Internal nodes lie in index range 0 to `n//2 - 1` when n>1.
- Leaves lie in index range `n//2` to n−1.

Example with n=6:

~~~text
Index:       0  1  2 | 3  4  5
Role:        I  I  I | L  L  L
~~~

Nodes at indices 0, 1, and 2 are internal nodes; indices 3, 4, and 5 are leaves. A node may have only a left child without a right child — for example, index 2 in a 6-element array has its left child at index 5 while right child index 6 does not exist. This is valid because the last level is filled from left to right.

### Node Depth from Index

With 0-based indexing, the node at index i has depth:

\[
depth(i)=\lfloor\log_2(i+1)\rfloor.
\]

Examples:

| Index | i+1 | Depth |
|---:|---:|---:|
| 0 | 1 | 0 |
| 1, 2 | 2, 3 | 1 |
| 3, 4, 5, 6 | 4, 5, 6, 7 | 2 |
| 7–14 | 8–15 | 3 |

This is another reason a level-order array represents a heap so cleanly: both depth and family relationships follow directly from the index.

## 6. Min-Heap and Max-Heap

A **min-heap** guarantees:

\[
A[parent(i)]\le A[i]\quad\text{for all }i>0.
\]

Because every parent is less than or equal to its children, the smallest element is always at root `A[0]`.

A **max-heap** guarantees:

\[
A[parent(i)]\ge A[i]\quad\text{for all }i>0.
\]

The largest element is at the root.

A heap only guarantees order between a node and its direct children; by transitivity, a parent is also no larger than any of its descendants in a min-heap, but two sibling subtrees have no relative order. Hence a heap array **is not sorted in ascending order**.

Valid min-heap example:

~~~text
          1
        /   \
       4     2
      / \   /
     9   7 5
~~~

The array [1, 4, 2, 9, 7, 5] is a min-heap even though 4 precedes 2 and 9 precedes 5.

### A Heap Is Not a BST

| Property | Binary heap | BST |
|---|---|---|
| Shape | Complete | Not required to be complete |
| Ordering | Parent ≤ child (min) or parent ≥ child (max) | Every left key < node < every right key |
| Priority element | At the root | Min/max typically on an outer path |
| Arbitrary key search | O(n) | O(h), O(log n) if balanced |
| Get min/max | O(1) at root depending on heap type | O(h) by traversing to leftmost/rightmost node |
| Next element in order | Not natural | Can be supported via inorder/successor |

Do not use BST search logic to look up a key in a heap: the two subtrees are not partitioned by left/right key ranges.

## 7. Inserting an Element: Sift-Up

In a min-heap, add the new element at the **end of the array** to preserve the complete tree shape. Then, if the element is smaller than its parent, swap it with its parent. Repeat until:

- It reaches the root, or
- Its parent is less than or equal to the current element.

This process is called **sift-up**, **bubble-up**, or **percolate-up**.

Example of inserting 1 into a heap:

~~~text
Before:
          2
        /   \
       4     3
      / \
     9   7

Step 1: append 1 at the end (index 5)
          2
        /   \
       4     3
      / \   /
     9   7 1

Step 2: compare with parent at index 2 (value 3), swap
          2
        /   \
       4     1
      / \   /
     9   7 3

Step 3: compare with parent at index 0 (value 2), swap
          1
        /   \
       4     2
      / \   /
     9   7 3
~~~

The new element travels only along its ancestors. Since a complete heap has height O(log n), the maximum number of swaps is O(log n).

### 0-Based Pseudocode

~~~python
def push(heap, value):
    heap.append(value)
    i = len(heap) - 1

    while i > 0:
        parent = (i - 1) // 2
        if heap[parent] <= heap[i]:
            break
        heap[parent], heap[i] = heap[i], heap[parent]
        i = parent
~~~

For a max-heap, invert the comparison condition: stop when parent ≥ new element; otherwise swap.

## 8. Extracting the Root: Sift-Down

In a min-heap, the smallest element sits at index 0. When extracting it:

1. Save the root value to return.
2. Take the last element in the array and place it at index 0.
3. Remove the last slot from the array.
4. Compare the current node with its existing children.
5. Swap with the **smaller child** if that child is smaller than the parent.
6. Repeat downward until the heap invariant is restored.

This process is called **sift-down**, **bubble-down**, or **heapify-down**.

~~~text
Initial heap:
          1
        /   \
       4     2
      / \   /
     9   7 5

Extract 1, move last element 5 to root:
          5
        /   \
       4     2
      / \
     9   7

Swap with smaller child 2:
          2
        /   \
       4     5
      / \
     9   7
~~~

**You must choose the smaller child in a min-heap.** Swapping with the larger child can leave the heap-order violated with the other child.

### 0-Based Pseudocode

~~~python
def pop_min(heap):
    if not heap:
        raise IndexError("pop from empty heap")

    minimum = heap[0]
    last = heap.pop()

    if heap:
        heap[0] = last
        i = 0
        n = len(heap)

        while True:
            left = 2 * i + 1
            right = left + 1
            smallest = i

            if left < n and heap[left] < heap[smallest]:
                smallest = left
            if right < n and heap[right] < heap[smallest]:
                smallest = right

            if smallest == i:
                break

            heap[i], heap[smallest] = heap[smallest], heap[i]
            i = smallest

    return minimum
~~~

If the heap has only one element, `last` is the root just extracted; the array becomes empty and no sift-down is needed. If a node has only a left child, the loop still works properly because `left < n` and `right < n` are checked independently.

## 9. Python Implementation of MinHeap

The following class uses a 0-based array and provides common operations:

~~~python
from __future__ import annotations


class MinHeap:
    def __init__(self, values=()):
        self.data = list(values)
        self._heapify()

    def __len__(self) -> int:
        return len(self.data)

    def __bool__(self) -> bool:
        return bool(self.data)

    def peek(self) -> int:
        if not self.data:
            raise IndexError("peek from empty heap")
        return self.data[0]

    def push(self, value: int) -> None:
        self.data.append(value)
        i = len(self.data) - 1

        while i > 0:
            parent = (i - 1) // 2
            if self.data[parent] <= self.data[i]:
                break

            self.data[parent], self.data[i] = (
                self.data[i],
                self.data[parent],
            )
            i = parent

    def pop(self) -> int:
        if not self.data:
            raise IndexError("pop from empty heap")

        minimum = self.data[0]
        last = self.data.pop()

        if self.data:
            self.data[0] = last
            self._sift_down(0)

        return minimum

    def _sift_down(self, i: int) -> None:
        n = len(self.data)

        while True:
            left = 2 * i + 1
            right = left + 1
            smallest = i

            if left < n and self.data[left] < self.data[smallest]:
                smallest = left
            if right < n and self.data[right] < self.data[smallest]:
                smallest = right

            if smallest == i:
                return

            self.data[i], self.data[smallest] = (
                self.data[smallest],
                self.data[i],
            )
            i = smallest

    def _heapify(self) -> None:
        # Leaves do not need sift-down; start from the last internal node.
        for i in range(len(self.data) // 2 - 1, -1, -1):
            self._sift_down(i)


heap = MinHeap([9, 4, 7, 1, 0, 3, 2])

assert heap.peek() == 0
assert heap.pop() == 0
heap.push(1)
assert heap.peek() == 1
assert [heap.pop() for _ in range(len(heap))] == [1, 2, 3, 4, 7, 9]
~~~

This class illustrates an integer min-heap. In a general-purpose library, we can accept a comparator or key function to determine object priority; in that case, we must ensure consistent comparisons and handle equal-priority ties.

## 10. Bottom-Up Heapify: Building a Heap in O(n)

Given an arbitrary array, the straightforward way is to push each element one by one. Each push takes O(log n), totaling O(n log n). But there is a better method: **bottom-up heapify** (Floyd's algorithm).

Idea:

1. Leaves automatically satisfy heap-order because they have no children.
2. Start at the last internal node, index `n//2 - 1`.
3. Sift-down each node in reverse order back to the root.
4. When processing a node, its subtrees are already heaps; we only need to push that node down to its proper place.

~~~text
Initial array:
[9, 4, 7, 1, 0, 3, 2]

Internal nodes in processing order: 2, 1, 0
- Sift-down index 2
- Sift-down index 1
- Sift-down index 0

One valid min-heap result:
[0, 1, 2, 9, 4, 3, 7]
~~~

### Why Not O(n log n)?

Not every node has to travel down height log n:

- About half of the nodes are leaves and need no sifting.
- About a quarter of the nodes can move down at most one level.
- About an eighth can move down at most two levels.
- The number of nodes able to move down t levels decreases exponentially.

The total number of steps is bounded by a sum of the form:

\[
n\left(\frac{1}{2}\cdot 0+
\frac{1}{4}\cdot 1+
\frac{1}{8}\cdot 2+\cdots\right)=O(n).
\]

Therefore bottom-up heapify runs in **O(n)**, faster than pushing n elements individually in O(n log n).

## 11. Time and Space Complexity

For a heap with n elements, the height is O(log n) because of the complete tree shape.

| Operation | Complexity | Explanation |
|---|---:|---|
| peek | O(1) | Read root at index 0 |
| push | O(log n) | Append to end then sift-up |
| pop | O(log n) | Replace root with last element then sift-down |
| bottom-up heapify | O(n) | Process internal nodes from bottom to top |
| Arbitrary key search | O(n) | Heap lacks ordering between two branches |
| Traverse all elements | Θ(n) | Must visit every element |
| Storage | O(n) | One array holding n elements |
| Swap during sift | O(1) each | At most O(log n) swaps |

### Auxiliary Space

The heap stores n elements directly in an array, so storage is O(n). Iterative sift-up/sift-down operations use O(1) auxiliary space. If implemented recursively, the call stack can take O(log n), whereas an iterative version avoids this overhead.

### Why Is peek Faster Than pop?

`peek` only reads the root without altering the structure. `pop` must move the last element to the root and restore order along a downward path, so it is O(log n).

## 12. A Heap Does Not Keep the Array Sorted

A min-heap only guarantees that each parent is no larger than its children. It does not guarantee that elements in the left subtree are smaller than every element in the right subtree.

Example:

~~~text
          1
        /   \
       4     2
      / \   /
     9   7 5
~~~

The level-order array is [1, 4, 2, 9, 7, 5]. This array is not sorted ascending, yet it is still a min-heap.

If all elements are needed in ascending order, you can pop n times for a total of O(n log n), or use heapsort. Never read a heap array sequentially and assume it is ordered.

### Searching for a Specific Value

To search for 7 in the heap above, you cannot compare with 1 and choose solely left or right as in a BST. After the root, both subtrees could contain 7. In the worst case, O(n) elements must be inspected.

Heaps are optimized for **accessing the priority element at the root**, not arbitrary key lookup.

## 13. Using a Heap as a Priority Queue

Ordinary queues usually process in FIFO order; priority queues process the highest/lowest-priority element first.

Scheduler examples:

- The task with the earliest deadline is processed first.
- The simulation event with the smallest timestamp is extracted first.
- The job with the lowest cost is picked first in an optimization algorithm.

A min-heap fits when smaller priority means more urgent. A max-heap fits when larger priority should be extracted first.

If two elements have the same priority, a basic heap does not guarantee FIFO ordering between them. Add a tie-breaking rule if business logic requires it.

In Python, the `heapq` library provides min-heap operations on a list; it uses the same 0-based convention without wrapping the list in a pointer-based tree class.

## 14. Checking the Heap Invariant and Edge Cases

A min-heap validator can verify that no child element is smaller than its parent:

~~~python
def is_min_heap(values: list[int]) -> bool:
    n = len(values)

    for i in range(1, n):
        parent = (i - 1) // 2
        if values[parent] > values[i]:
            return False

    return True


assert is_min_heap([])
assert is_min_heap([5])
assert is_min_heap([1, 4, 2, 9, 7, 5])
assert not is_min_heap([1, 4, 0])
~~~

When the heap is represented as a 0-based array, checking every index from 1 to n−1 suffices; there is no need to reconstruct a tree. The validator runs in O(n) time and O(1) auxiliary space.

### Edge Cases to Watch

- **Empty heap:** `peek` and `pop` must raise an error or return an absent result per API contract.
- **Single element:** `pop` empties the array; no sift-down.
- **Two elements:** root has only a left child; do not access the out-of-bounds right child.
- **Odd/even element counts:** do not assume every internal node has two children.
- **Duplicate keys:** min-heap permits parent equal to child when the invariant uses `<=`; no need to eliminate duplicates.
- **Equal priorities:** if stable order is required, add a sequence number.
- **Custom comparison:** comparator must be consistent; `NaN` values or non-total orders can break assumptions.

## 15. Common Mistakes

1. **Mixing 0-based and 1-based formulas.** Pick one convention and use it consistently.
2. **Forgetting child bounds checks.** A computed index existing arithmetically does not mean the element exists.
3. **Confusing a complete tree with a full/perfect tree.** A heap may miss nodes on the last level as long as it fills from left to right.
4. **Keeping heap-order while ignoring the shape invariant.** Index formulas then no longer describe a complete tree accurately.
5. **Assuming a heap array is sorted.** It only has parent–child ordering.
6. **Using a heap for arbitrary key lookup.** Worst-case search is O(n), not O(log n).
7. **Picking the larger child during min-heap sift-down.** You must swap with the smaller child to keep both edges valid.
8. **Forgetting to shrink size before sifting after pop.** The removed last element no longer belongs to the heap.
9. **Not updating the index after swapping in sift-up.** Continue from the parent position that just received the element.
10. **Heapifying bottom-up starting at the wrong index.** The last internal node in 0-based indexing is `n//2 - 1`.
11. **Thinking bottom-up heapify is O(n log n).** Total work is O(n) because most nodes are near the leaves.
12. **Assuming every internal node always has two children.** The last internal node may have only a left child.
13. **Using an inconsistent comparator.** Priority relationships must form a sufficiently stable ordering.
14. **Expecting a heap to be stable on equal priorities.** Add a sequence number if FIFO on ties is needed.
15. **Reversing max-heap/min-heap meaning.** Clarify whether smaller or larger values are extracted first.

## 16. Self-Check Exercises

Use the following 0-based min-heap for questions 1–6:

~~~text
Index:  0  1  2  3  4  5
Value: [2, 4, 3, 9, 7, 5]
~~~

**Question 1.** Compute the parent, left child, and right child of the node at index 2. Which children actually exist?

**Question 2.** Which index is the parent of the node at index 4? Verify with the 0-based formula.

**Question 3.** For n=6, list the indices of internal nodes and leaf nodes.

**Question 4.** If value 1 is inserted, at which index is the new element added? Describe the sift-up swaps and resulting array.

**Question 5.** If the minimum is popped from the initial heap, which element moves to the root temporarily? After sift-down, what is the valid heap array?

**Question 6.** Why must sift-down in a min-heap pick the smaller of the two children?

**Question 7.** Write the parent/left/right formulas for a 1-based array and state the root position.

**Question 8.** A tree has valid parent–child ordering, but the last level has a gap on the left and a node on the right. Is it a binary heap stored in an array using standard formulas? Why?

**Question 9.** Why is `peek` O(1) while `pop` is O(log n)?

**Question 10.** Why is bottom-up heapify O(n), whereas pushing each element individually can be O(n log n)?

**Question 11.** An application needs to take the task with the earliest deadline. Should it use a min-heap or max-heap if smaller deadlines mean earlier? If two tasks have the same deadline and FIFO order is required, what should be added?

**Question 12.** Compare a heap and a balanced BST when needing to extract the smallest element, search for an arbitrary key, and traverse all keys in ascending order.

### Answer Hints

1. For i=2: parent=(2−1)//2=0; left=5; right=6. Index 5 exists, index 6 does not.
2. parent(4)=(4−1)//2=1.
3. Internal nodes: 0, 1, 2. Leaves: 3, 4, 5.
4. Append 1 at index 6; parent at index 2 has value 3 so swap, then parent at index 0 has value 2 so swap again. Array: **[1, 4, 2, 9, 7, 5, 3]**.
5. Move last element 5 to root temporarily: [5, 4, 3, 9, 7]. Sift with smaller child 3: [3, 4, 5, 9, 7].
6. If swapped with the larger child, the remaining smaller child would still be smaller than the new parent, violating min-heap order.
7. Root at index 1; parent=i//2; left=2i; right=2i+1.
8. No. It violates the shape invariant of a complete binary tree; standard index formulas assume the last level fills contiguously from left to right.
9. `peek` only reads index 0. `pop` replaces the root with the last element and travels down at most height O(log n).
10. Most nodes sit near leaves so sift-down is very short; total work across levels sums to O(n). Individual pushes can travel up O(log n) each time, summing over n pushes to O(n log n).
11. **Min-heap**. Add `sequence_number` to a composite key `(deadline, sequence_number)` so tasks with equal deadlines follow FIFO.
12. A heap gets min in O(1) and pops min in O(log n), yet searches arbitrary keys in O(n) and ascending traversal requires repeated pops. A balanced BST searches keys in O(log n), gets min in O(log n) or O(1) if a min pointer is cached, and inorder traverses the full order in Θ(n).

## Key Takeaways

A binary heap is stored in an array because it is always a **complete binary tree**, with nodes placed contiguously in level order. With 0-based arrays, parent(i)=(i−1)//2, left(i)=2i+1, right(i)=2i+2; with 1-based arrays, parent(i)=i//2, left(i)=2i, right(i)=2i+1. Always verify child indices are less than n before accessing them.

The **shape invariant** guarantees the array–tree mapping; the **heap-order invariant** guarantees parents have priority at least as high as children in a min-heap (or largest in a max-heap). These two conditions are distinct and both are required. Inserting uses **sift-up**, extracting the root uses **sift-down**, and building a heap from an arbitrary array via Floyd's bottom-up algorithm takes O(n).

A heap gives O(1) peek, O(log n) push/pop, O(n) heapify, yet O(n) arbitrary key lookup. It suits priority queues needing repeated min/max extraction; if key lookup and full ordered traversal are required, consider a balanced BST or another structure.
