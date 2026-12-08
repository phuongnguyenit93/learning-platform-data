# Inserting Elements via Sift-Up

An ordinary queue removes elements in first-come, first-served order. In many problems, however, the next element to process is the one with the **highest priority**: an urgent job, an event approaching its deadline, or the vertex with the smallest distance in a shortest-path algorithm. The right structure for this operation is a **priority queue**.

A **binary heap** is a common implementation of a priority queue. When inserting an element, we place it in the next empty slot at the end of the complete tree, then compare it with its parent and swap when needed. This process of an element moving upward toward the root is called **sift-up** (also known as *bubble-up* or *swim*).

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on **inserting elements via sift-up**, covering complete tree shape, heap invariants, array representation, min-heap/max-heap, correctness proofs, and operation costs.

After this lesson, you can:

- Distinguish a heap's shape invariant from its heap-order invariant.
- Explain why a new element is always added at the end of the complete tree.
- Compute the parent index of an element in a zero-based array.
- Trace sift-up step by step for min-heaps and max-heaps.
- Write an iterative `push` operation that terminates properly once the parent has appropriate priority.
- Prove that insertion preserves both heap invariants.
- Analyze best-case, worst-case, and auxiliary space complexity.
- Use a heap as the backing structure for a priority queue and handle elements with equal priority.

## 1. What Is a Binary Heap?

A binary heap is a binary tree that satisfies two conditions simultaneously:

1. **Shape invariant:** the tree is a complete binary tree.
2. **Heap-order invariant:** each node satisfies the appropriate priority relationship with its direct children.

These two invariants solve different problems. The shape invariant lets us store the tree compactly in an array; the order invariant lets us retrieve the highest-priority element at the root.

### 1.1. Complete Binary Tree

A complete binary tree has every level before the last level filled. The last level is filled from **left to right**, leaving no gap before an existing node.

Valid example:

```text
              2
            /   \
           5     3
          / \   /
         9   7 8
```

This tree's last level is filled from left to right. The following tree is incomplete because it leaves an empty slot on the left while placing a node on the right:

```text
              2
            /   \
           5     3
            \   /
             7 8
```

A heap does not require height balancing via rotations like an AVL tree. The complete shape naturally bounds tree height logarithmically.

### 1.2. Min-Heap and Max-Heap

**Min-heap:** each parent's key is less than or equal to each child's key: `parent <= child`. The root holds the smallest element.

**Max-heap:** each parent's key is greater than or equal to each child's key: `parent >= child`. The root holds the largest element.

Min-heap example:

```text
              1
            /   \
           5     2
          / \   / \
         9   7 8   3
```

Max-heap example with the same set of values:

```text
              9
            /   \
           7     8
          / \   / \
         1   5 2   3
```

Equal keys are permitted. A min-heap only requires parents not to exceed children; a max-heap only requires parents not to be less than children. There is no ordering requirement between siblings.

### 1.3. A Heap Is Not a Sorted Array

In the min-heap `[1, 5, 2, 9, 7, 8, 3]`, the smallest element `1` is at the root, yet the array is not ascending: `5` precedes `2`.

A heap guarantees only **parent–child** order, not ordering across every pair of elements. Consequently:

- `peek` retrieves the highest-priority element at the root in `O(1)`.
- Searching for an arbitrary value lacks an `O(log n)` bound like BST search; it typically takes `O(n)` traversal.
- Inserting an element may cause it to move up several levels.

## 2. Array Representation of a Heap

Because a complete tree has no gaps between positions on the last level, we can store nodes in *level order* inside a contiguous array.

With 0-based indexing:

| Position | Formula |
| --- | --- |
| Parent of node at index `i` | `(i - 1) // 2`, when `i > 0` |
| Left child | `2*i + 1` |
| Right child | `2*i + 2` |
| Root node | `0` |

For example, the array:

`[2, 5, 3, 9, 7, 8]`

is interpreted as:

```text
Index:        0
             [2]
            /   \
Index:     1     2
          [5]   [3]
          / \   /
Index:   3   4 5
        [9] [7][8]
```

Index arithmetic allows moving up to a parent or down to children without storing parent/left/right pointers in each node.

### 2.1. Why Append at the End of the Array?

If a heap currently has `n` elements, valid positions in the level-order layout are `0, 1, ..., n-1`. The next position is `n`.

Adding the new element at index `n`:

- Preserves all preceding positions.
- Fills the exact next empty slot on the last level.
- Creates no gaps on the left.
- Preserves the complete binary tree property.

Inserting a new element into the middle of the array can break the correspondence between subtree indices and complete tree shape. Trying to search for an arbitrary position with a fitting value can violate the shape invariant.

## 3. The Sift-Up Idea

Suppose we have a min-heap and want to insert `1`:

`[2, 5, 3, 9, 7, 8]`.

Perform two phases:

1. **Append:** add `1` at the end of the array, at index `6`.
2. **Sift-up:** compare the new element with its parent. If the new element is smaller than its parent, swap them. Continue from the new position until no swap is needed or the root is reached.

### 3.1. Step-by-Step Trace

<text color="secondary" size="sm">Min-heap · inserting key 1</text>

```text
Step 0 — Initial heap:

              2
            /   \
           5     3
          / \   /
         9   7 8

Step 1 — Append 1 at the next position:

              2
            /   \
           5     3
          / \   / \
         9   7 8   1

Step 2 — Parent of 1 is 3, since 1 < 3: swap:

              2
            /   \
           5     1
          / \   / \
         9   7 8   3

Step 3 — New parent of 1 is 2, since 1 < 2: swap:

              1
            /   \
           5     2
          / \   / \
         9   7 8   3
```

Array changes:

| Phase | Array |
| --- | --- |
| Initial | `[2, 5, 3, 9, 7, 8]` |
| Append | `[2, 5, 3, 9, 7, 8, 1]` |
| Swap with parent `3` | `[2, 5, 1, 9, 7, 8, 3]` |
| Swap with parent `2` | `[1, 5, 2, 9, 7, 8, 3]` |

After the last step, `1` is at the root so there is no parent left to compare against. The heap remains complete and every parent's value is no greater than its children's.

### 3.2. Pseudocode for Min-Heap

```text
PUSH(heap, value):
    append value to end of heap
    i = last index

    while i > 0:
        p = (i - 1) // 2

        if heap[p] <= heap[i]:
            break

        swap(heap[p], heap[i])
        i = p
```

For a max-heap, simply invert the stopping condition:

```text
        if heap[p] >= heap[i]:
            break
```

Or write both using one general priority comparison: swap only if the child has higher priority than its parent.

## 4. Step-by-Step Algorithm

Suppose the heap currently has `n` elements and the array uses 0-based indexing.

**Step 1 — Append at end.** Call `append(value)`. The new element is at index `i=n`.

**Step 2 — Compute parent.** While `i>0`, the parent index is `p=(i-1)//2`.

**Step 3 — Check order.** For a min-heap, if `heap[p] <= heap[i]`, stop. Otherwise, the parent–child edge violates order and needs swapping.

**Step 4 — Swap and move up.** Swap the two elements and set `i=p`. The new element has moved up one level.

**Step 5 — Terminate.** Stop when the new element no longer has higher priority than its parent or has reached the root (`i=0`).

Each iteration strictly decreases the new element's index from `i` to `(i-1)//2`, so the algorithm is guaranteed to terminate.

## 5. Python Implementation for Min-Heap and Max-Heap

We can write one binary heap class taking a comparison function `higher_priority(a, b)`:

- Returns `True` if `a` has higher priority than `b`.
- Min-heap uses `a < b`.
- Max-heap uses `a > b`.

This lets us share the same sift-up logic without writing two nearly identical versions.

```python
from collections.abc import Callable
from typing import Generic, TypeVar


T = TypeVar("T")


class BinaryHeap(Generic[T]):
    def __init__(self, higher_priority: Callable[[T, T], bool]):
        self._items: list[T] = []
        self._higher_priority = higher_priority

    def __len__(self) -> int:
        return len(self._items)

    def push(self, value: T) -> None:
        # 1. Preserve complete tree shape by appending.
        self._items.append(value)
        child = len(self._items) - 1

        # 2. Only the new element can violate its parent relationship.
        while child > 0:
            parent = (child - 1) // 2

            # Parent already has priority at least as high as child: done.
            if not self._higher_priority(
                self._items[child],
                self._items[parent],
            ):
                break

            self._items[parent], self._items[child] = (
                self._items[child],
                self._items[parent],
            )
            child = parent

    def peek(self) -> T:
        if not self._items:
            raise IndexError("peek from empty heap")
        return self._items[0]

    def is_valid(self) -> bool:
        for child in range(1, len(self._items)):
            parent = (child - 1) // 2
            if self._higher_priority(
                self._items[child],
                self._items[parent],
            ):
                return False
        return True


min_heap = BinaryHeap[int](higher_priority=lambda a, b: a < b)
for value in [2, 5, 3, 9, 7, 8, 1]:
    min_heap.push(value)

assert min_heap.peek() == 1
assert min_heap.is_valid()
assert len(min_heap) == 7

max_heap = BinaryHeap[int](higher_priority=lambda a, b: a > b)
for value in [2, 5, 3, 9, 7, 8, 1]:
    max_heap.push(value)

assert max_heap.peek() == 9
assert max_heap.is_valid()
```

`is_valid()` verifies every parent–child edge, which is useful for learning and testing. Do not call it after every insertion in performance-critical programs, as it scans `O(n)` edges.

### 5.1. Why Use Strict Comparison?

For a min-heap, the comparator uses `<`, not `<=`. If parent and child are equal, no swap is needed: the `parent <= child` invariant already holds.

The comparator should be consistent and define a reasonable priority order (typically a strict weak ordering). Do not allow an element's priority to mutate silently while it resides in the heap; such changes can break the invariant without any sift-up/sift-down running.

## 6. Why Does Sift-Up Preserve Both Invariants?

We prove shape and order separately.

### 6.1. Shape Invariant Is Preserved

Before insertion, the array represents a complete tree of `n` nodes. The new element is appended at index `n`, the exact next level-order position.

Sift-up only **swaps values** between two array slots; it does not add, delete, or relocate slots. Hence the tree shape never changes after the append.

### 6.2. Order Invariant Is Restored

Before insertion, every parent–child edge is valid. Because the new element is a leaf, it introduces only one new edge: the edge from its parent to its new position.

For a min-heap:

- If the parent is less than or equal to the new element, the new edge is valid and the algorithm stops.
- If the new element is smaller than its parent, swapping moves the new element up.
- The old parent moves down to the child position; its relationship with its existing subtrees stays valid because the old parent was already no greater than its old children.
- After the swap, the only edge that can still violate order is the edge from the new position of the ascending element to its new parent.

Thus, after each iteration, the entire heap is valid except at most one edge along the new element's upward path. When the element stops or reaches the root, no violating edge remains; the heap is completely valid.

### 6.3. Loop Invariant

At the start of each iteration:

1. The array still represents a complete binary tree.
2. All edges not on the path from the new element's current position to the root satisfy the heap invariant.
3. If any violation exists, it lies solely between the new element and its direct parent.

Each swap moves the new element up one level. When the termination condition holds, the heap invariant is restored across the entire tree.

## 7. Example Where No Swap Is Needed

Not every insertion requires the element to travel upward.

Min-heap:

```text
              2
            /   \
           5     3
```

Insert `7`:

```text
              2
            /   \
           5     3
          /
         7
```

The parent of `7` is `5`. Since `5 <= 7`, we stop immediately after appending.

The best case takes only one comparison (if the element is not at the root) and zero swaps. If the heap had only one element before insertion, the new element is at index `1`, still requiring just one edge check.

## 8. Sift-Up in a Max-Heap

In a max-heap, larger values must move upward. Simply invert the comparison direction.

Example heap:

```text
              9
            /   \
           7     8
          / \
         2   5
```

Insert `10`:

```text
Append:
              9
            /   \
           7     8
          / \   /
         2   5 10

Swap with parent 8:
              9
            /   \
           7    10
          / \   /
         2   5  8

Swap with parent 9:
             10
            /  \
           7    9
          / \  /
         2  5 8
```

The initial array `[9, 7, 8, 2, 5]` becomes `[10, 7, 9, 2, 5, 8]` after appending and two swaps.

## 9. Time and Space Complexity

Let `n` be the number of elements **after insertion**.

### 9.1. Heap Height

A heap is a complete binary tree. At depth `d`, node indices range from `2^d - 1` to `2^(d+1) - 2`. With `n` nodes, the maximum depth is:

`h = floor(log2(n))`.

The new element can travel at most from the last position up to the root, so the maximum number of iterations is `h`.

### 9.2. Time Complexity of Sift-Up and Push

| Operation Part | Work | Complexity |
| --- | --- | --- |
| Append to pre-allocated array | Write element to last slot | `O(1)` |
| Best-case sift-up | Parent already in order or element at root | `O(1)` |
| Worst-case sift-up | Travel from new leaf all the way to root | `O(log n)` |
| Append to dynamic array | May reallocate buffer and copy | Amortized `O(1)`; single resize can be `O(n)` |

Each sift-up iteration performs one comparison and at most one swap. Because height is `O(log n)`, sift-up alone has `O(log n)` worst-case time. With a standard dynamic array, append is amortized `O(1)`, giving `push` amortized `O(log n)` cost. For a single call that triggers resizing and copying all elements, actual time can be `O(n)`. If the array already has sufficient capacity, `push` is bounded by `O(log n)`.

### 9.3. Memory

When using a dynamic array:

- Inserting an element needs one storage slot; occasionally the array must reallocate and copy internally.
- Iterative sift-up uses only a few index variables and temporary variables.
- Auxiliary space of the sift-up algorithm is `O(1)`, excluding new memory if the array grows.
- Total memory to store the heap is `O(n)`.

If sift-up is implemented recursively, the call stack can use `O(log n)`; the iterative version avoids this memory overhead.

## 10. Priority Queue Backed by a Heap

A priority queue provides an abstract interface:

- `push(item)`: add an element with its priority.
- `peek()`: inspect the highest-priority element.
- `pop()`: retrieve and remove the highest-priority element.

A binary heap supports `push` via sift-up and typically supports `pop` by moving the last element to the root and sifting down (*sift-down*). This lesson focuses on `push`; the other two operations place insertion in the proper priority-queue context.

For example, a job-processing system can use a min-heap ordered by due time:

```text
Task A: deadline 14:00
Task B: deadline 10:30
Task C: deadline 12:15

Min-heap prioritizes earliest deadline:
root = Task B (10:30)
```

When a new job arrives with an earlier deadline than the root, `push` moves it upward through parent–child comparisons. Choosing the right comparator defines what "highest priority" means.

## 11. Multiple Elements with Equal Priority

A heap is not inherently **stable**. If two elements share the same priority, the structure does not guarantee that the one added earlier will be extracted first.

If the application needs stable ordering, add an increasing counter as a secondary criterion:

```python
from itertools import count


sequence = count()
stable_min_heap = BinaryHeap(
    higher_priority=lambda a, b: (a[0], a[1]) < (b[0], b[1])
)

stable_min_heap.push((2, next(sequence), "task A"))
stable_min_heap.push((1, next(sequence), "task B"))
stable_min_heap.push((2, next(sequence), "task C"))
```

Each element is `(priority, sequence_number, payload)`. In a min-heap, smaller priority wins; on equal priority, smaller sequence number (arrived earlier) wins. The comparator never needs to compare payloads.

## 12. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Inserting at an arbitrary position | Breaks complete tree shape | Always append at the end of the array |
| Appending without sifting up | New parent–child edge may violate order | Compare and swap along upward path |
| Sifting up by comparing with siblings | Siblings do not determine the heap invariant | Compare only with the direct parent |
| Using 1-based parent formula on 0-based array | Wrong indices or wrong slots accessed | Use `(i-1)//2` when `i>0` |
| Forgetting to update index after swap | Repeats same slot or takes wrong path | Assign `i = parent` after swapping |
| Using min-heap condition for max-heap | Root is no longer the largest element | Flip comparator according to heap type |
| Using `<=` for strict priority check | Equal elements get swapped needlessly | Use strict comparator such as `<` or `>` |
| Thinking a heap array is sorted | Arbitrary search assumptions fail | Infer only parent–child relationships |
| Assuming a heap preserves insertion order on ties | Unstable extraction behavior | Add sequence number if stability is needed |
| Mutating priority directly while inside heap | Can break the invariant | Update through controlled API and re-sift, or remove and re-insert |
| Calling `O(n)` validator on every push | Inflates operation cost | Use validator only in testing |

## 13. Practice Exercises

**Exercise 1 — Index formulas.** In a 0-based array, what are the parent, left-child, and right-child indices of the element at index `i=10`?

**Exercise 2 — Min-heap trace.** Insert `4` into min-heap `[2,5,3,9,7,8]`. Write the array after appending and after each swap.

**Exercise 3 — Max-heap trace.** Insert `12` into max-heap `[10,7,9,2,5,8]`. How many levels does it move up, and what is the final array?

**Exercise 4 — Early stop.** `7` is inserted into min-heap `[1,4,2,8,6]`. Does the algorithm swap anything? Why?

**Exercise 5 — Invariant.** After appending an element, why can only the edge between the new node and its parent violate the heap-order property?

**Exercise 6 — Proof.** State the loop invariant of sift-up and explain why upon termination every parent–child edge is valid.

**Exercise 7 — Complexity.** Why is worst-case sift-up `O(log n)` while auxiliary space of the iterative version is `O(1)`? Under what situation can a single `push` on a dynamic array take `O(n)`?

**Exercise 8 — Distinction.** Why can `[1,5,2,9,7,8,3]` be a min-heap even though it is not ascending from left to right?

**Exercise 9 — Equal priorities.** Does a heap guarantee two tasks with equal priority are processed in arrival order? If needed, design a secondary comparison key.

**Exercise 10 — Bug hunt.** A push function appends an element and then uses `parent = i // 2`. Where is the bug if the array is 0-based? What is the right formula?

<details>
<summary>Answer Hints</summary>

1. Parent is `(10-1)//2 = 4`; left child is `21`; right child is `22`.
2. Append: `[2,5,3,9,7,8,4]`. Parent of `4` is `3`, no swap since `3 <= 4`. Final result stays as the appended array.
3. Append `12`: `[10,7,9,2,5,8,12]`; swap with parent `9`: `[10,7,12,2,5,8,9]`; swap with parent `10`: `[12,7,10,2,5,8,9]`. Moves up two levels.
4. No swaps. `7` is appended at index 5, whose parent at index 2 is `2`; `2 <= 7`.
5. Old edges did not change; the new node is a leaf so it creates only one new edge to its parent.
6. All edges outside the new element's path are valid; any violation can only be between the new element and its direct parent. Each swap raises the new element one level. When the parent has priority at least as high as the child or the root is reached, no violation remains.
7. Height of a complete binary tree is `floor(log2 n)`, so loop iterations are at most logarithmic. The loop uses only indices and temporaries, creating no call stack. A dynamic array may allocate a new buffer and copy `n` elements when capacity fills; amortized push cost remains `O(log n)`.
8. A min-heap only requires each parent not to exceed its direct children; it does not require two branches or the whole array to be ascending.
9. No. Add a sequence number and compare `(priority, sequence_number)` so earlier arrivals win on equal priorities.
10. `i//2` belongs to other indexing conventions and is wrong for 0-based arrays. Use `(i-1)//2` when `i>0`.

</details>

## 14. Key Takeaways

**Inserting into a binary heap consists of appending then sifting up.** Appending at the end of the array keeps the tree complete; then compare the new element with its parent and swap whenever it has higher priority. In a 0-based array, the parent of index `i>0` is `(i-1)//2`.

A min-heap brings the smallest value to the root; a max-heap brings the largest value to the root. Sift-up travels only along the path from the new node to the root, so worst-case time is `O(log n)`, best-case is `O(1)`, and auxiliary space of the iterative version is `O(1)`. With a dynamic array, `push` costs amortized `O(log n)`; an individual call may take `O(n)` if it triggers reallocation and copying. A heap maintains parent–child ordering rather than sorting the entire array; if stable ordering is needed on equal priorities, add a sequence number to the comparison key.
