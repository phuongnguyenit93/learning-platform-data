# Heaps: insert, extract extremum, priority update, and bottom-up construction

A heap is a data structure commonly used to implement a priority queue. It allows accessing the element with the highest or lowest priority right at the top, while supporting element insertion and extremum extraction in \(O(\log n)\) time. Crucially, a heap does not maintain a full ordering like a binary search tree; it only maintains an ordering relationship between each parent and its children. Thanks to this weaker requirement, a heap can be stored compactly in an array.

This lesson focuses on binary heaps, including inserting an element, extracting the extremum, updating the priority of an element whose position is known, and building a heap from an unordered array. We also analyze why update operations take \(O(\log n)\) time, whereas the bottom-up heap construction algorithm takes only \(O(n)\), not \(O(n\log n)\).

## 1. Learning objectives

After this lesson, you can:

- Distinguish the shape property and the order property of a heap.
- Describe min-heaps, max-heaps, and the array representation of a binary heap.
- Compute parent, left child, and right child indices in a 0-indexed array.
- Perform peek extremum, insert, and extract extremum operations.
- Explain how to update priority and choose the upward or downward adjustment direction.
- Distinguish updating an element at a known index from searching for an element by value.
- Build a heap bottom-up using the sift-down operation.
- Prove that heap construction time is \(O(n)\) by counting nodes by height.
- Choose a heap construction method suited to the input and usage requirements.
- Recognize common mistakes regarding indices, priority order, duplicate elements, and position updates.

## 2. What is a heap?

A binary heap is a nearly complete binary tree that satisfies the heap-order property.

A nearly complete binary tree has levels in which every level except the last is completely filled; nodes in the last level are arranged contiguously from left to right. This shape allows storing the tree in an array without per-node pointers.

The heap-order property specifies the relationship between a node and its children:

- **Min-heap:** the parent's key is less than or equal to each child's key.
- **Max-heap:** the parent's key is greater than or equal to each child's key.

In a min-heap, the smallest element is always at the root. In a max-heap, the largest element is always at the root.

### 2.1. A heap is not a binary search tree

In a binary search tree, keys in the left and right subtrees must satisfy a comparison rule against the parent node. That rule supports searching for a specific key.

In a heap, we only know a parent has priority no lower than its children according to the heap's convention. There is no guarantee that every element in the left subtree is smaller than every element in the right subtree, or vice versa.

For example, the following array is a valid min-heap:

\[
[2,5,3,9,8,7,4].
\]

We can check each parent-child pair:

- \(2\le 5\) and \(2\le 3\).
- \(5\le 9\) and \(5\le 8\).
- \(3\le 7\) and \(3\le 4\).

However, the array is not sorted in ascending order. A heap only guarantees that the extremum element sits at the root, not a total ordering.

### 2.2. Two properties that must be maintained

Every heap update operation must preserve both properties:

1. **Shape property:** the tree remains nearly complete.
2. **Order property:** every parent node still satisfies the heap-order relation with its children.

Inserting an element must place it in the next empty position in the last level to preserve shape. Removing the root element must replace it with the last node and then restore order. Updating priority does not change shape, yet can violate order toward the parent or toward the children.

## 3. Array representation of a heap

Because the tree is nearly complete, we store nodes in level order, from left to right, in an array \(A\).

With 0-based indexing, the node at position \(i\) has:

\[
\operatorname{parent}(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad (i>0),
\]

\[
\operatorname{left}(i)=2i+1,
\qquad
\operatorname{right}(i)=2i+2.
\]

If a child index is not less than the array size, the corresponding child node does not exist.

For example, with the array:

\[
A=[2,5,3,9,8,7,4],
\]

we have:

| Index | Value | Parent | Left child | Right child |
|---:|---:|---:|---:|---:|
| 0 | 2 | None | 1 (5) | 2 (3) |
| 1 | 5 | 0 (2) | 3 (9) | 4 (8) |
| 2 | 3 | 0 (2) | 5 (7) | 6 (4) |
| 3 | 9 | 1 (5) | None | None |

With \(n\) elements, childless nodes occupy positions \(\lfloor n/2\rfloor\) through \(n-1\). Therefore, the last internal node can begin processing from:

\[
\left\lfloor\frac n2\right\rfloor-1.
\]

This is the starting point of the bottom-up heap construction algorithm.

### 3.1. Heap height

A heap with \(n\) nodes has height:

\[
h=\lfloor\log_2 n\rfloor.
\]

Because each level doubles the maximum number of nodes, height grows logarithmically with element count.

A path from the root to a leaf has length at most \(O(\log n)\). The sift-up and sift-down operations only travel along one such path, so they can complete in \(O(\log n)\).

## 4. Peeking the extremum element

In a min-heap, the smallest element is at position 0:

\[
\operatorname{min}(A)=A[0].
\]

In a max-heap, the largest element is at position 0:

\[
\operatorname{max}(A)=A[0].
\]

Therefore, peeking the extremum requires no tree traversal and takes:

\[
T_{\text{peek}}(n)=\Theta(1).
\]

This operation does not remove the element from the heap and does not modify the structure.

If the heap is empty, no extremum element exists. Implementations must define clear behavior, such as returning an empty status, an optional value, or raising an error appropriate to the programming language.

## 5. Inserting an element: sift-up

To insert a key \(x\) into a heap:

1. Place \(x\) at the end of the array, i.e., the next empty slot in level order.
2. Compare it with its parent node.
3. If the heap-order relation is violated, swap the two nodes.
4. Continue checking at the new position until no violation remains or the root is reached.

Moving a node upward toward the root is called **sift-up** or **bubble-up**.

### 5.1. Sift-up in a min-heap

In a min-heap, if the key at position \(i\) is smaller than its parent's key, swap them. Stop when:

- \(i=0\), meaning the node has reached the root; or
- \(A[\operatorname{parent}(i)]\le A[i]\).

Pseudocode:

~~~text
sift_up(A, i):
    while i > 0:
        p = (i - 1) // 2
        if A[p] <= A[i]:
            break
        swap(A[p], A[i])
        i = p
~~~

Insert operation:

~~~text
insert_min_heap(A, x):
    append x to A
    sift_up(A, length(A) - 1)
~~~

For a max-heap, the comparison condition reverses: swap when the child's key is greater than the parent's key.

### 5.2. Insertion example

Start with the min-heap:

\[
[2,5,3,9,8,7,4].
\]

Insert key \(1\). First place \(1\) at the end:

\[
[2,5,3,9,8,7,4,1].
\]

Position 7 has parent at position:

\[
\left\lfloor\frac{7-1}{2}\right\rfloor=3.
\]

The parent has value 9. Since \(1<9\), swap:

\[
[2,5,3,1,8,7,4,9].
\]

Node \(1\) is now at position 3; its parent at position 1 has value 5. Since \(1<5\), swap again:

\[
[2,1,3,5,8,7,4,9].
\]

The next parent is the root with value 2. Since \(1<2\), swap once more:

\[
[1,2,3,5,8,7,4,9].
\]

The new node has reached the root. Both the nearly complete shape and the min-heap property are preserved.

### 5.3. Time analysis of insertion

Appending an element at the end of the array takes \(O(1)\) amortized time in the dynamic array model. Sift-up travels upward at most the height of the heap:

\[
h=O(\log n).
\]

Therefore:

\[
T_{\text{insert}}(n)=O(\log n).
\]

In the worst case, the new key may have to travel from a leaf to the root, so the upper bound is tight:

\[
T_{\text{insert}}(n)=\Theta(\log n).
\]

If the dynamic array must reallocate, a single isolated insertion can cost \(O(n)\) due to copying the array; yet that cost is amortized across the sequence of insertions. The heap adjustment cost remains \(O(\log n)\).

## 6. Extracting the extremum: sift-down

In a min-heap, extracting the extremum removes the smallest element at the root. One cannot merely delete position 0 in the array because trailing elements would have to shift and the tree shape would break.

How to perform it:

1. Save the value at the root to return.
2. Take the last element of the array and place it at the root.
3. Remove the last position, as that element has been moved to the root.
4. Compare the node at the root with its children.
5. If a child is smaller than the parent, swap with the **smaller child**.
6. Continue at the new position until the min-heap property is restored.

Moving a node downward is called **sift-down** or **heapify-down**.

### 6.1. Why swap with the smaller child?

In a min-heap, the parent must be no larger than either child. Suppose the current node has value 8, left child is 3, and right child is 5.

If 8 is swapped with left child 3, node 3 moves up to parent and satisfies order with both children. Node 8 moves down to the left child position; we continue checking its children.

If instead 8 were swapped with right child 5, node 5 would move up to parent while the left child remained 3. Then the parent with value 5 would be larger than left child 3, so a violation would still remain.

Therefore, in a min-heap one must pick the child with the smallest key among existing children. In a max-heap one must pick the child with the largest key.

### 6.2. Sift-down pseudocode for min-heap

~~~text
sift_down(A, i):
    n = length(A)

    while true:
        left = 2 * i + 1
        right = 2 * i + 2
        smallest = i

        if left < n and A[left] < A[smallest]:
            smallest = left

        if right < n and A[right] < A[smallest]:
            smallest = right

        if smallest == i:
            break

        swap(A[i], A[smallest])
        i = smallest
~~~

Extract minimum operation:

~~~text
extract_min(A):
    if length(A) == 0:
        report empty heap

    answer = A[0]
    last = remove_last(A)

    if length(A) > 0:
        A[0] = last
        sift_down(A, 0)

    return answer
~~~

The case where the heap has only one element must be handled: removing the last element empties the array without accessing position 0 again.

### 6.3. Extract minimum example

Consider the min-heap:

\[
[1,2,3,5,8,7,4,9].
\]

The returned element is \(1\). Move the last element \(9\) to the root and remove the last position:

\[
[9,2,3,5,8,7,4].
\]

The two children of the root are 2 and 3. Pick the smaller child 2, swap:

\[
[2,9,3,5,8,7,4].
\]

At the new position of 9, the two children are 5 and 8. Pick 5 and swap:

\[
[2,5,3,9,8,7,4].
\]

Node 9 now has no child smaller than itself, so stop. The array is once again a valid min-heap.

### 6.4. Time analysis of extract extremum

Reading the root and taking the last element costs \(O(1)\). Sift-down only descends one path from the root toward a leaf, of maximum length \(O(\log n)\).

Therefore:

\[
T_{\text{extract}}(n)=O(\log n).
\]

In the worst case, the last element may travel down near the leaf level:

\[
T_{\text{extract}}(n)=\Theta(\log n).
\]

Peeking only reads the root so it is \(O(1)\), whereas extracting must restore the heap so it is \(O(\log n)\).

## 7. Updating an element's priority

In a priority queue, an element may change priority as system state changes. For example:

- A task needs earlier processing after discovering it is more important.
- A tentative path in a shortest-path algorithm is improved.
- An event is rescheduled to an earlier or later time.
- A job has its priority weight increased or decreased.

If the element's position \(i\) in the heap is already known, we can update its key and restore the heap via sift-up or sift-down.

### 7.1. Priority update in a min-heap

In a min-heap, a smaller key means higher priority.

- If the new key is smaller than the old key, the element may need to move up: use sift-up.
- If the new key is larger than the old key, the element may need to move down: use sift-down.
- If the key is unchanged, no adjustment is needed.

Pseudocode:

~~~text
change_key_min(A, i, new_key):
    old_key = A[i]
    A[i] = new_key

    if new_key < old_key:
        sift_up(A, i)
    else if new_key > old_key:
        sift_down(A, i)
~~~

In a max-heap, the adjustment direction reverses according to the priority definition. If the key increases in a max-heap, the node may move up; if the key decreases, the node may move down.

### 7.2. Decrease-key example

Consider the min-heap:

\[
[2,5,3,9,8,7,4].
\]

Suppose the element at position 4 with key 8 is decreased to 1:

\[
[2,5,3,9,1,7,4].
\]

The parent of position 4 is position 1, key 5. Since \(1<5\), swap:

\[
[2,1,3,9,5,7,4].
\]

The next parent is the root with key 2. Since \(1<2\), swap again:

\[
[1,2,3,9,5,7,4].
\]

The heap is valid.

### 7.3. Increase-key example

Still with a min-heap:

\[
[1,2,3,5,8,7,4].
\]

Suppose the key at the root increases from 1 to 10:

\[
[10,2,3,5,8,7,4].
\]

The two children have keys 2 and 3. Pick 2, swap:

\[
[2,10,3,5,8,7,4].
\]

The two children of node 10 are now 5 and 8. Pick 5:

\[
[2,5,3,10,8,7,4].
\]

Node 10 has no remaining child smaller than itself, so stop.

### 7.4. Time analysis and key condition

If the element's index is already known, changing the key only needs one sift-up or sift-down path:

\[
T_{\text{change-key}}(n)=O(\log n).
\]

However, a heap does not support arbitrary search by value in \(O(\log n)\). If only the key or element ID is known without its position, one may have to scan the array:

\[
T_{\text{find}}(n)=O(n).
\]

Only then can the heap be adjusted in \(O(\log n)\). Total time remains:

\[
O(n)+O(\log n)=O(n).
\]

This is why a priority queue needing frequent updates is often paired with an **indexed heap** or a lookup map from element ID to array position.

### 7.5. Indexed heap

An indexed heap additionally maintains a mapping:

\[
\operatorname{pos}[id]=\text{current position of element }id.
\]

Whenever two elements are swapped in the array, both positions must be updated in the mapping table. Then:

- Finding an element's position by ID: expected \(O(1)\) with a hash table or \(O(1)\) if IDs directly index into a suitable domain.
- Updating priority after knowing the position: \(O(\log n)\).
- Inserting and deleting must also update the mapping so stale positions are not kept.

If one forgets to update the position map when sift-up or sift-down swaps elements, subsequent updates can act on the wrong element.

### 7.6. Strategy of inserting a new entry instead of updating in place

Some implementations do not support direct decrease-key. When priority changes, they insert a new entry containing the new key and mark the old entry as stale. When extracting the extremum, the program skips stale entries.

This strategy is easy to implement, yet the heap can hold multiple entries for the same element. Therefore:

- The number of entries in the heap can exceed the number of active tasks.
- Time and memory depend on the total number of updates, not just the current number of tasks.
- A way to identify which entry is still valid is needed.

If bounding heap size is needed and updates are frequent, an indexed heap usually provides better control.

## 8. Bottom-up heap construction

Suppose we have an unsorted array of \(n\) elements and want to turn it into a min-heap or max-heap.

There are two simple ways:

1. Start with an empty heap and insert \(n\) elements one by one.
2. Treat the input array as a nearly complete binary tree, then adjust nodes from the bottom up.

The second method is called **bottom-up heap construction** or **build-heap**. It takes \(O(n)\) time, better than the \(O(n\log n)\) worst-case bound of inserting elements one by one.

### 8.1. Idea of bottom-up construction

Leaves have no children, so they automatically satisfy the heap-order property. We only need to adjust internal nodes.

Iterate through internal nodes in descending index order, starting from:

\[
i=\left\lfloor\frac n2\right\rfloor-1
\]

and ending at root \(0\).

At each node \(i\), call sift-down. Because child nodes have indices larger than \(i\), they have already been processed. Thus, the two subtrees of node \(i\) are already heaps when we adjust the parent.

Pseudocode for building a min-heap:

~~~text
build_min_heap(A):
    n = length(A)

    for i = n // 2 - 1 down to 0:
        sift_down(A, i)
~~~

To build a max-heap, reverse the comparison in sift-down.

### 8.2. Example of building a min-heap

Given the initial array:

\[
A=[9,4,7,1,3,6,2].
\]

We have \(n=7\), so the last internal node has index:

\[
\left\lfloor\frac72\right\rfloor-1=2.
\]

Process in order \(2,1,0\).

**Step 1 — node 2:** value 7, children are 6 and 2. Pick 2, swap:

\[
[9,4,2,1,3,6,7].
\]

**Step 2 — node 1:** value 4, children are 1 and 3. Pick 1, swap:

\[
[9,1,2,4,3,6,7].
\]

**Step 3 — node 0:** value 9, children are 1 and 2. Pick 1, swap:

\[
[1,9,2,4,3,6,7].
\]

Continue sifting down at position 1. The two children are 4 and 3; pick 3:

\[
[1,3,2,4,9,6,7].
\]

The result is a valid min-heap:

\[
[1,3,2,4,9,6,7].
\]

The array is not fully sorted; it only satisfies the condition that each parent is no larger than its children.

## 9. Why is build-heap \(O(n)\)?

A naive analysis might say there are \(O(n)\) nodes and each sift-down costs \(O(\log n)\), concluding \(O(n\log n)\). This is a valid upper bound yet not tight, because most nodes lie near the leaves and can only move down very few levels.

To obtain a tighter bound, count nodes by height.

Define the height of a node as the maximum number of edges from that node down to a leaf in its subtree. Leaves have height 0. A node of height \(h\) needs at most \(O(h)\) sift-down steps.

In a nearly complete binary tree:

- The number of nodes of height 0 is roughly \(n/2\).
- The number of nodes of height 1 is at most \(\lceil n/4\rceil\).
- The number of nodes of height 2 is at most \(\lceil n/8\rceil\).
- In general, the number of nodes of height \(h\) is at most \(\left\lceil n/2^{h+1}\right\rceil\).

Total sift-down work is bounded by:

\[
T(n)
\le
\sum_{h=0}^{\lfloor\log_2 n\rfloor}
\left\lceil\frac{n}{2^{h+1}}\right\rceil O(h).
\]

Factoring out \(n\):

\[
T(n)=
O\left(
n\sum_{h=0}^{\lfloor\log_2 n\rfloor}
\frac{h}{2^{h+1}}
+
\sum_{h=0}^{\lfloor\log_2 n\rfloor}h
\right).
\]

The series:

\[
\sum_{h=0}^{\infty}\frac{h}{2^{h+1}}
\]

converges to a finite constant. The remaining ceiling-error term sums to \(O((\log n)^2)\), also bounded by \(O(n)\). Therefore:

\[
\boxed{T_{\text{build-heap}}(n)=O(n)}.
\]

The algorithm must read or process the input array of \(n\) elements, so heap construction time in the standard model has lower bound \(\Omega(n)\). Combining both sides:

\[
\boxed{T_{\text{build-heap}}(n)=\Theta(n)}.
\]

This is an important difference between bottom-up heap construction and inserting elements one by one.

### 9.1. Comparing the two heap construction methods

| Construction method | Work | Time |
|---|---|---:|
| Insert \(n\) elements sequentially | Each insertion may sift-up \(O(\log n)\) | \(O(n\log n)\) |
| Bottom-up construction | Sift-down internal nodes in reverse order | \(\Theta(n)\) |

Sequential insertion can be convenient when data arrives as a stream and the heap must be maintained after each element. Bottom-up construction is suitable when the entire input array is already available and creating the heap upfront is desired.

## 10. Operation complexity table

For a binary heap stored in an array, typical costs are:

| Operation | Condition | Time |
|---|---|---:|
| Peek extremum | Heap non-empty | \(\Theta(1)\) |
| Insert element | Array has space or allocation cost is amortized | \(O(\log n)\) |
| Extract extremum | Heap non-empty | \(O(\log n)\) |
| Change key | Element index known | \(O(\log n)\) |
| Search element by value | No auxiliary index table | \(O(n)\) |
| Bottom-up build-heap | Array of \(n\) elements already available | \(\Theta(n)\) |
| Traverse all elements | Full array must be visited | \(\Theta(n)\) |

This table assumes key comparison has \(O(1)\) cost. If keys are long strings or complex data structures, multiply comparison counts by the corresponding comparison cost.

## 11. Invariants and correctness arguments

One way to verify heap algorithms is identifying which parts of the structure are valid before and after each operation.

### 11.1. Correctness of sift-up

Suppose the heap is valid before insertion. When adding a new node at the end:

- The nearly complete shape remains valid because the new node occupies the next empty slot.
- Only the relationship between the new node and its parent can violate order.
- Sift-up swaps the new node with its parent only when the heap-order relation is violated.
- After each swap, subtrees below still keep the heap property; the new position of the node being checked only remains to be tested against its new parent.

When the algorithm stops, the new node is no longer smaller than its parent in a min-heap or has reached the root. No other relations are broken. Thus the heap is valid.

### 11.2. Correctness of sift-down

Suppose both subtrees of node \(i\) are already min-heaps. When node \(i\) violates order, pick the smallest child and swap with the parent:

- The smallest of the three values—parent, left child, right child—is moved up to the parent position.
- The new parent's order relations with both children are satisfied.
- The node pushed down can only violate order with children at its new position.
- Therefore, it suffices to continue sift-down down the chosen branch.

Upon stopping, no violations remain along that path. Other branches are untouched, so the subtree at \(i\) becomes a heap.

### 11.3. Correctness of build-heap

Iterate internal nodes from highest index to lowest. When reaching node \(i\), all of its children have indices greater than \(i\) and have already been processed. Thus both subtrees are already heaps.

Applying sift-down at \(i\) turns the subtree rooted at \(i\) into a heap. By reverse induction on the index, after processing node 0, the entire tree is a heap.

## 12. Duplicate elements and tie-breaking criteria

Heaps allow multiple elements with the same key. In a min-heap, if two nodes are equal, the parent-less-than-or-equal-to-child relation is still satisfied. The algorithm can stop when keys are equal without swapping.

If an application needs a stable order among elements with equal priority, storing only the priority key is not enough. One can compare by pairs:

\[
(\text{priority},\text{sequence}).
\]

In a min-heap, the element with smaller priority is extracted first; if priorities are equal, the one with smaller sequence is extracted first. A sequence counter incrementing at insertion time distinguishes arrival order.

One must ensure the comparison function creates a consistent order. If the comparison rule is not transitive or changes while elements are in the heap, the heap-order property may no longer be reliable.

## 13. Memory and variants

A binary heap stored in an array requires:

- \(O(n)\) slots to store \(n\) elements.
- \(O(1)\) auxiliary memory for iterative sift-up and sift-down.
- \(O(\log n)\) stack space if sift-down is implemented recursively.
- An extra \(O(n)\) memory if using a position table for an indexed heap.

A dynamic array may reserve capacity larger than the current element count to reduce reallocations. Spare capacity does not change the \(O(n)\) memory order.

Some variants:

- **Binary heap:** each node has at most two children; simple and common.
- **d-ary heap:** each node has at most \(d\) children; height drops to \(O(\log_d n)\), yet sift-down must examine up to \(d\) children at each level.
- **Indexed heap:** adds a position map to support updating elements by ID.
- **Stable heap:** adds a secondary key component to resolve equal priorities.

No single variant is best for all problems. One must consider frequencies of insert, extract extremum, key update, memory requirements, and comparison cost.

## 14. Common mistakes

- **Confusing a heap with a sorted array.** A heap only guarantees parent-child relations.
- **Forgetting the shape property.** When inserting, place the element at the end of the array; when removing the root, move the last element up to replace it.
- **Sifting down with the wrong child.** A min-heap must pick the smallest child; a max-heap must pick the largest child.
- **Not checking child indices.** The last internal node may have only a left child, or leaves have none.
- **Using wrong index formulas.** For a 0-based array, parent is \(\lfloor(i-1)/2\rfloor\), left child is \(2i+1\), right child is \(2i+2\).
- **Assuming key updates always sift-up.** Increasing a key in a min-heap may need sift-down.
- **Searching for an arbitrary element in a heap assuming \(O(\log n)\).** Without an index map, general search can cost \(O(n)\).
- **Forgetting to update the position map when swapping.** An indexed heap will return wrong positions if the mapping is not kept synchronized.
- **Concluding build-heap is \(O(n\log n)\).** One must count by node heights; most nodes lie near the leaves.
- **Using bottom-up build-heap when data arrives one element at a time and results are needed after each insertion.** In streaming cases, insert operations may be more appropriate.
- **Ignoring the empty or single-element heap case.** These cases easily cause out-of-bounds access.
- **Not defining how equal keys are handled.** If stability is needed, include a tie-breaker in the comparison.

## 15. Self-practice exercises

### Exercise 1: Checking a min-heap

Is the following array a min-heap?

\[
[3,5,4,9,8,7,6].
\]

**Solution.** Yes. Root 3 is no larger than 5 and 4; node 5 is no larger than 9 and 8; node 4 is no larger than 7 and 6. Every parent-child relation is valid.

### Exercise 2: Computing parent and child indices

In a 0-indexed array, a node at position 10 has its parent, left child, and right child at which positions?

**Solution.**

\[
parent(10)=\left\lfloor\frac{9}{2}\right\rfloor=4,
\]

\[
left(10)=21,\qquad right(10)=22.
\]

A child exists only if its index is smaller than the array size.

### Exercise 3: Inserting into a min-heap

Insert key 2 into the min-heap:

\[
[3,5,4,9,8,7,6].
\]

**Solution.** Place 2 at the end:

\[
[3,5,4,9,8,7,6,2].
\]

Swap with parent 9:

\[
[3,5,4,2,8,7,6,9].
\]

Swap next with parent 5:

\[
[3,2,4,5,8,7,6,9].
\]

Swap next with root 3:

\[
[2,3,4,5,8,7,6,9].
\]

### Exercise 4: Choosing key-update direction

In a min-heap, a key at an internal node increases from 4 to 12. Should we sift-up or sift-down?

**Solution.** Sift-down. An increased key can become larger than one or both child keys, while creating no violation with its parent in the direction needing handling.

### Exercise 5: Build-heap complexity

Why cannot we multiply node count \(n\) by the \(O(\log n)\) cost of sift-down to conclude a tight bound of \(O(n\log n)\)?

**Solution.** Because not every node has height \(\log n\). The number of nodes of height \(h\) decreases exponentially, at most \(\lceil n/2^{h+1}\rceil\). Total work:

\[
O\left(n\sum_{h\ge0}\frac{h}{2^{h+1}}+(\log n)^2\right)=O(n).
\]

### Exercise 6: Searching for an element by key

A min-heap without an index map contains \(n\) elements. Only the ID of the element to update is known, not its position. Can its key be updated in \(O(\log n)\)?

**Solution.** Cannot be guaranteed. The element must be found first, which can cost \(O(n)\). After finding its position, sift-up or sift-down costs \(O(\log n)\), so the total remains \(O(n)\). An indexed heap can support faster position lookup.

### Exercise 7: Choosing a heap construction method

You already have an array of one million keys and want to create a min-heap before processing. Should you insert elements one by one or use bottom-up build-heap?

**Solution.** Bottom-up build-heap takes \(\Theta(n)\) time, whereas inserting elements one by one has an \(O(n\log n)\) upper bound. When all data is already available, bottom-up is usually the more efficient choice.

## 16. Conclusion

A binary heap maintains two properties: a nearly complete tree and heap order between parents and children. Thanks to array storage, a heap requires no per-node pointers and performs priority operations efficiently.

In a min-heap, the smallest element sits at the root; in a max-heap, the largest element sits at the root. Inserting places an element at the end and sifts up. Extracting the extremum replaces the root with the last element and sifts down. Updating a key requires knowing the element's position and choosing the adjustment direction based on whether the key increased or decreased. Operations following a path of the tree take \(O(\log n)\) time, while peeking the extremum is \(O(1)\).

When the entire input array is already available, building a heap bottom-up by sifting down internal nodes in reverse order achieves \(\Theta(n)\). The reason is that most nodes sit near the leaves and need very few adjustment steps. Clearly distinguishing per-operation costs, element lookup, and initial construction helps choose the right priority queue structure for real-world problems.
