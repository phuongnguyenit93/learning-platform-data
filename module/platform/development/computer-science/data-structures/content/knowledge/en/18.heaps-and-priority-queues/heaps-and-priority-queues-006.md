# Bottom-Up Heap Construction in Linear Time

When given an unsorted array of n elements to turn into a heap, there are two common ways: insert each element into an initially empty heap, or **build the heap bottom-up** (*bottom-up heap construction*). The second method starts at the last parent nodes, repairs each subtree into a heap, and walks backward toward the root. Even though a single sift-down can take O(log n), the total cost of the entire process is only **O(n)**.

A common pitfall is thinking "n nodes, each can move down O(log n), so total time is O(n log n)." Most nodes lie near the leaves and can move down only one or a few levels; only very few nodes near the root can travel far. Summing the cost by each node's height gives a linear total.

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. This lesson explains array representation of heaps, the bottom-up algorithm, correctness proofs, the O(n) analysis, comparison with repeated insertion, and Python implementation.

## 1. Binary Heaps and the Invariants to Maintain

A **binary heap** is a complete binary tree satisfying an ordering invariant between parent and children.

There are two common kinds:

- **Max-heap:** each parent node's key is greater than or equal to each child's key. The root holds the largest element.
- **Min-heap:** each parent node's key is less than or equal to each child's key. The root holds the smallest element.

Max-heap example:

~~~text
             90
           /    \
         70      80
        /  \    /  \
       20  50  60  30
~~~

Every parent–child edge satisfies parent >= child. However, a heap **is not a sorted array**: there is no requirement that every element on the left be smaller or larger than every element on the right. We only know the local priority relationship between parent and child.

### 1.1. Two Independent Invariants

A binary heap must preserve simultaneously:

1. **Shape invariant:** the tree is a complete binary tree; all levels before the last are full, and the last level is filled from left to right.
2. **Heap-order invariant:** max-heap has parent >= child; min-heap has parent <= child.

When represented in a contiguous array, the shape invariant is naturally satisfied: nodes are placed in level order with no gaps in between. The heapify algorithm primarily restores heap-order.

## 2. Array Representation of a Heap

For a 0-based array, a node at index i has:

\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

If i > 0, the parent index is:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor.
\]

Example:

~~~text
Array: [90, 70, 80, 20, 50, 60, 30]

Index:   0   1   2   3   4   5   6

                  90 (0)
                /        \
             70 (1)      80 (2)
             /   \        /   \
          20 (3) 50 (4) 60 (5) 30 (6)
~~~

Because of the complete shape, we do not need left/right pointers per node. Parent/child relations are computed via O(1) index arithmetic.

### 2.1. Leaf Nodes and Last Internal Node

For an array of n elements, leaves occupy indices from:

\[
\left\lfloor\frac{n}{2}\right\rfloor
\]

to n-1.

Therefore, the last internal node has index:

\[
last\_parent=\left\lfloor\frac{n}{2}\right\rfloor-1.
\]

If n < 2, this expression is negative and the heap-building loop does not run; an empty or single-element array is already a heap.

## 3. Bottom-Up Heap Construction Idea

Suppose the initial array contains arbitrary elements:

~~~text
[4, 10, 3, 5, 1]
~~~

Instead of inserting elements one by one from the start:

1. Treat all leaf nodes as valid one-element heaps.
2. Start from the last parent node.
3. Use sift-down to turn the subtree rooted at that node into a heap.
4. Walk backward through earlier parent nodes up to the root.

For a 0-based array with n elements:

~~~text
for i = floor(n / 2) - 1 downto 0:
    sift_down(i)
~~~

When processing index i, i's subtrees have already been processed. Thus we only need to push the value at i down to its right place to restore heap-order for the subtree rooted at i.

### 3.1. Step-by-Step Example

Input array:

~~~text
Index:  0   1   2   3   4
Value: [4, 10, 3, 5, 1]
~~~

With n = 5, the last parent is `floor(5/2)-1 = 1`. We process `i = 1` first, then `i = 0`.

**Step 1 — i = 1**

Node 10 has two children 5 and 1. In a max-heap, 10 is already larger than both children, so no swap is needed.

~~~text
[4, 10, 3, 5, 1]
~~~

**Step 2 — i = 0**

Node 4 has two children 10 and 3. Pick the larger child 10 and swap:

~~~text
[10, 4, 3, 5, 1]
~~~

Value 4 moves down to index 1. There, its two children are 5 and 1; pick 5 and swap:

~~~text
[10, 5, 3, 4, 1]
~~~

The final array is a max-heap:

~~~text
             10
           /    \
          5      3
         / \
        4   1
~~~

Every parent node is greater than or equal to its children.

## 4. Sift-Down: Moving a Node to a Valid Position

For a max-heap, sift-down at index i assumes the left and right subtrees are already max-heaps. We need to repair the relation between node i and its children.

Rule:

1. Find the largest among existing children.
2. If the current node >= largest child, stop.
3. Otherwise, swap the current node with the largest child.
4. Continue sift-down at the new position of the descending node.

Pseudocode:

~~~text
sift_down_max(a, i, n):
    while i has at least one child:
        left = 2*i + 1
        right = left + 1
        largest = i

        if left < n and a[left] > a[largest]:
            largest = left

        if right < n and a[right] > a[largest]:
            largest = right

        if largest == i:
            stop

        swap(a[i], a[largest])
        i = largest
~~~

In each iteration, the node moves down one level. Since a binary heap has height O(log n), a single sift-down takes O(log n) in the worst case.

### 4.1. Why Must We Swap with the Largest Child?

Suppose a max-heap has parent node x and two subtrees that are already heaps. If x is smaller than one or both children, we must promote the largest of the three values to the parent position.

Swapping x with the smaller child while the other child is larger leaves the new parent still smaller than the remaining child, keeping heap-order broken. Swapping with the largest child guarantees the promoted value is greater than or equal to both children at that level.

After the swap, the subtree at x's new position may no longer be a heap because x just moved down into it. We continue repairing that single subtree. The other subtree is untouched.

For a min-heap, the rule is symmetric: pick the smallest child and swap when the parent is larger than that child.

## 5. Bottom-Up Build Max-Heap Algorithm

Iterative implementation:

~~~python
def sift_down_max(a, start, end):
    # end is the exclusive upper bound of the heap region.
    root = start

    while True:
        left = 2 * root + 1
        if left >= end:
            return

        right = left + 1
        largest = left

        if right < end and a[right] > a[left]:
            largest = right

        if a[root] >= a[largest]:
            return

        a[root], a[largest] = a[largest], a[root]
        root = largest


def build_max_heap(a):
    n = len(a)

    # Nodes from n//2 to n-1 are leaves.
    for start in range(n // 2 - 1, -1, -1):
        sift_down_max(a, start, n)

    return a
~~~

The function mutates the input array in place (*in-place*) and returns that same array. If the caller needs to preserve the original array, pass a copy.

### 5.1. Min-Heap Implementation

A min-heap chooses the smaller child instead of the larger child:

~~~python
def sift_down_min(a, start, end):
    root = start

    while True:
        left = 2 * root + 1
        if left >= end:
            return

        right = left + 1
        smallest = left

        if right < end and a[right] < a[left]:
            smallest = right

        if a[root] <= a[smallest]:
            return

        a[root], a[smallest] = a[smallest], a[root]
        root = smallest


def build_min_heap(a):
    n = len(a)

    for start in range(n // 2 - 1, -1, -1):
        sift_down_min(a, start, n)

    return a
~~~

Both algorithms share the same O(n) complexity. The only differences are comparison direction and which extremum rises to the root.

## 6. Why Must We Go Bottom-Up?

Suppose we process the root first. When sifting down the root, the subtrees below may not yet be heaps; swapping a node into an unrepaired subtree does not guarantee ending with a valid heap.

Bottom-up uses reverse level-order:

- Leaves are already heaps because a single-node tree is valid.
- Parents of leaves are repaired after their children are heaps.
- Parents of valid subtrees are repaired next.
- Finally the root is repaired once both left and right subtrees are heaps.

This is an inductive argument over processing order.

### 6.1. Loop Invariant

Right before the loop processes index i, every node with index greater than i has already been processed if it is an internal node; leaves are already heaps. Because i's children always have indices greater than i, both subtrees rooted at `left(i)` and `right(i)` are already heaps.

After `sift_down(i)`, the subtree rooted at i becomes a heap. As the loop moves to `i-1`, this invariant continues to hold.

When `i = 0` finishes, the entire array is a max-heap.

## 7. Proof of Correctness

The proof splits into two parts: sift-down is correct when subtrees are already heaps, and bottom-up order guarantees that precondition.

### 7.1. Sift-Down Restores Heap-Order

Assume both subtrees of node i are already max-heaps.

- If `a[i] >=` both children, the parent–child relation at i is already valid; both subtrees remain valid, so the entire subtree rooted at i is a heap.
- If `a[i]` is smaller than the largest child, swap `a[i]` with the largest child. The promoted value at position i is `>=` both children, so the relation at i holds.
- Both subtrees were valid; after swapping, only the subtree receiving `a[i]` can fail at its new root. Continue sifting down there.
- When the algorithm stops, the current node is no smaller than any child. Levels above are already valid and untouched subtrees remain valid.

Therefore, after sift-down, the subtree rooted at i is a max-heap.

### 7.2. Bottom-Up Supplies Valid Subtrees

Leaf nodes have no children, so they are automatically heaps. The loop runs from larger indices to smaller indices; children of i always have indices larger than i and have already been processed or are leaves. Thus the precondition of sift-down always holds.

When root index 0 finishes, the subtree rooted at 0 is the entire heap. The algorithm is correct.

## 8. Why Is Total Time O(n) Rather Than O(n log n)?

A single sift-down can cost O(log n), yet not every node can travel down log n levels.

- Nearly half the nodes are leaves: zero sift-down work.
- About a quarter of the nodes have height at most 1: can move down at most one level.
- About an eighth of the nodes have height at most 2.
- Closer to the root, fewer nodes exist even though each can travel farther.

Let `height(v)` be the number of edges from node v to the deepest leaf in its subtree. Sift-down cost at v is `O(height(v)+1)`. Total work:

\[
T(n)=O\left(\sum_{v} (height(v)+1)\right).
\]

In a complete binary tree, the number of nodes of height h drops exponentially as h grows. We can bound the number of height-h nodes by `O(n/2^h)`. Therefore:

\[
T(n)=O\left(n\sum_{h\ge 0}\frac{h+1}{2^h}\right).
\]

The series:

\[
\sum_{h\ge 0}\frac{h+1}{2^h}
\]

converges to a constant. Hence:

\[
\boxed{T(n)=O(n)}.
\]

This is the core reason for linear time.

### 8.1. Total-Height Perspective

There is an equivalent view: instead of summing levels per sift-down call, sum the total number of levels every node can possibly be pushed down. Nodes near leaves contribute very little; nodes near the root are exponentially fewer. The sum of node heights in a complete binary tree is O(n).

This does not contradict heap height being O(log n). Height O(log n) is the longest path; heapify runs over **all internal nodes**, most of which have very short downward paths.

### 8.2. Comparison with Repeated Insertion

If starting from an empty heap and inserting n elements one at a time:

- Each push can sift up O(log n).
- Worst-case total is O(n log n).

If the array is already present and bottom-up heapify is used:

- Each node is processed at most once as the root of a sift-down.
- Most nodes move down only a few levels.
- Total is O(n).

| Build Method | Worst-Case Total Time | Auxiliary Space |
| --- | --- | --- |
| Insert n elements sequentially | O(n log n) | O(1) if in-place |
| Bottom-up heapify | O(n) | O(1) with iterative sift-down |
| Recursive bottom-up heapify | O(n) | O(log n) max call stack |

Sequential insertion remains useful when data arrives one element at a time and the heap must stay valid after each arrival. Bottom-up fits when the whole array is ready and we want to build a heap once.

## 9. Complete Example: Arbitrary Array to Max-Heap

~~~python
data = [4, 10, 3, 5, 1]

heap = build_max_heap(data)

assert heap == [10, 5, 3, 4, 1]
assert all(heap[(i - 1) // 2] >= heap[i]
           for i in range(1, len(heap)))
~~~

Checking the invariant with a loop:

~~~python
def is_max_heap(a):
    for child in range(1, len(a)):
        parent = (child - 1) // 2
        if a[parent] < a[child]:
            return False
    return True


def is_min_heap(a):
    for child in range(1, len(a)):
        parent = (child - 1) // 2
        if a[parent] > a[child]:
            return False
    return True
~~~

The validator checks each parent–child edge. For a binary heap, this local condition is the heap-order invariant; there is no need to check every pair of nodes.

### 9.1. Checking Shape in an Array Representation

When the heap is stored as a contiguous list without gaps, the shape invariant holds naturally. If an implementation uses node objects or an array with separate capacity and size, verify:

- Every logical index from 0 to size-1 contains exactly one node.
- No valid child index lies outside size.
- No node is referenced from multiple positions.
- If parent pointers exist, parent indices match the formula.

## 10. General Heapify and Handling Equal Keys

The previous examples use comparable integers. For objects, a priority key or stable comparator is needed.

For example, tasks with a `priority` field:

~~~python
tasks = [
    {"priority": 4, "name": "email"},
    {"priority": 1, "name": "urgent"},
    {"priority": 3, "name": "report"},
]
~~~

You can heapify an array of `(priority, sequence, task)` tuples to define ordering when priorities tie. If payloads are incomparable, `sequence` is a safe tie-breaker.

Heaps generally allow elements with equal priority. The max-heap invariant is `parent >= child`, not necessarily strict. When two elements are equal, no swap is needed solely for equality.

### 10.1. Do Not Assume Heapify Is Stable

Bottom-up heapify does not guarantee preserving initial order among elements with equal priority keys. If FIFO order within the same priority level is required, include a sequence number in the comparison key. Do not rely on initial positions hoping the heap will preserve stability automatically.

## 11. Using heapify in Python heapq

The Python standard library provides `heapq.heapify(list)`, converting a list into a **min-heap in place** in linear O(n) time.

~~~python
import heapq

values = [4, 10, 3, 5, 1]
heapq.heapify(values)

assert values[0] == 1
assert all(values[(i - 1) // 2] <= values[i]
           for i in range(1, len(values)))
~~~

Afterward:

- `heap[0]` is the smallest element.
- `heapq.heappush(heap, x)` adds an element.
- `heapq.heappop(heap)` extracts the smallest element.
- `heapq.heappushpop` and `heapq.heapreplace` combine push/pop with distinct semantics.

Do not assert that the list after `heapify` is sorted ascending. It only needs every parent `<=` child. Many distinct arrays can validly represent the same collection of elements.

### 11.1. Max-Heap with heapq

Traditional Python versions use a min-heap. A common way to simulate a max-heap with negatable numbers is storing `-priority`. For objects or complex keys, use a comparator wrapper or max-heap API if your Python version provides one. Do not assume every runtime version provides the same max-heap API.

## 12. Time and Space Complexity

| Task | Time | Auxiliary Space |
| --- | --- | --- |
| Search node in heap array | O(n) for arbitrary key search | O(1) |
| Sift-down one node | O(log n) worst-case | O(1) iterative |
| Bottom-up build heap | O(n) | O(1) iterative |
| Sequentially insert n elements | O(n log n) worst-case | O(1) if in-place |
| Check heap-order | O(n) | O(1) |
| Pop root element | O(log n) | O(1) |
| Peek root element | O(1) | O(1) |

In-place heapify needs no new nodes or auxiliary arrays; it only swaps elements inside the array. If a copy is made to keep the input intact, auxiliary space grows to O(n) for the copy.

### 12.1. Comparison Cost and Move Cost

O(n) assumes comparisons and swaps are O(1). If keys are large objects, comparators are expensive, or swaps move heavy payloads, actual runtime also depends on those costs. You can heapify indices or compact key tuples to reduce moving large payloads.

## 13. Common Mistakes

1. **Starting at the root and moving down.** Subtrees are not yet heaps, so sift-down's precondition fails.
2. **Wrong index for the last parent.** With 0-based indexing, start at `n//2 - 1`.
3. **Processing leaves as internal nodes.** Unnecessary; leaves are automatically heaps.
4. **Picking the smaller child when building a max-heap.** Must swap with the largest child to bring the maximum upward.
5. **Picking the larger child when building a min-heap.** Must swap with the smallest child.
6. **Stopping after one swap.** The descending node may still violate order with its new children.
7. **Forgetting to check `right < n`.** The last internal node may have only a left child.
8. **Wrong stopping condition on equal keys.** Heaps permit parent equal to child; no swap needed.
9. **Confusing heap-order with a sorted array.** Nodes on the same level or across two branches have no global order.
10. **Concluding heapify is O(n log n) because there are n sift-downs.** Each call's cost depends on node height, which is a small constant for most nodes; total is O(n).
11. **Using heapify when data arrives one element at a time.** If a valid heap is needed after every arrival, pushing element by element fits better.
12. **Forgetting to re-heapify after directly mutating many elements.** Arbitrary in-array edits can break heap-order; repair or rebuild the heap.
13. **Assuming heapify is stable on equal keys.** Add a tie-breaker if equal-priority order matters.
14. **Calling `heapq.heapify` and asserting the list is ascending.** Only heap-order is guaranteed.

## 14. Testing with Edge Cases

Test:

- Empty array.
- Single-element array.
- Two elements in both orders.
- Array already forming a heap.
- Array already sorted ascending or descending.
- Many equal elements.
- Negative and positive values.
- Odd and even lengths.
- Last internal node having only a left child.
- Large randomly distributed data.

A test helper checking both heap-order and element preservation:

~~~python
def test_build_max_heap(build_max_heap):
    cases = [
        [],
        [7],
        [1, 2],
        [2, 1],
        [4, 10, 3, 5, 1],
        [1, 2, 3, 4, 5, 6, 7],
        [7, 6, 5, 4, 3, 2, 1],
        [5, 5, 5, 5],
        [-3, 0, 8, -10, 2],
    ]

    for original in cases:
        result = build_max_heap(original.copy())

        assert is_max_heap(result)
        assert sorted(result) == sorted(original)
        assert len(result) == len(original)
~~~

The condition `sorted(result) == sorted(original)` confirms no elements were lost or duplicated. It does not check heap order; `is_max_heap` checks the parent–child invariant separately.

### 14.1. Verifying Correctness Against a Reference Model

Another approach is to heapify, repeatedly pop max, and compare with a descending sorted list:

~~~python
def drain_max_heap(heap):
    result = []
    while heap:
        result.append(heap[0])
        last = heap.pop()
        if heap:
            heap[0] = last
            sift_down_max(heap, 0, len(heap))
    return result


original = [4, 10, 3, 5, 1]
heap = build_max_heap(original.copy())

assert drain_max_heap(heap) == sorted(original, reverse=True)
~~~

This serves as an integration test of heapify with pop. The pop step here uses the same max sift-down function built earlier.

## 15. When Should You Use Bottom-Up Heapify?

Use bottom-up when:

- All data is already in an array.
- Creating an initial priority queue from a batch of data.
- Turning an unsorted list into a heap in place.
- Initializing the heap for heapsort.
- Building a heap from batch-loaded data.

Use element-by-element push when:

- Data arrives one element at a time and a valid heap is needed after every arrival.
- Each insertion requires immediate response.
- The full batch is not available to heapify at once.

If a new batch arrives after a heap already exists, consider appending the whole batch and re-heapifying in O(n+m), or pushing each item in O(m log(n+m)). The choice depends on batch size and update frequency.

## 16. Practice Exercises and Hints

**Exercise 1.** In a 0-based array of 11 elements, what is the index of the last parent node? Which indices are leaves?

*Hint:* `last_parent = 11//2 - 1 = 4`; leaves run from index 5 to 10.

**Exercise 2.** Why does bottom-up process indices downward from `n//2-1` to `0`?

*Hint:* Children always have larger indices than their parent. When processing a parent, its subtrees are already heaps or leaves.

**Exercise 3.** Sift-down a max-heap node with parent 4 and children 9 and 7. Which node should swap, and why?

*Hint:* Swap with 9. Swapping with 7 leaves the new parent 7 still smaller than child 9, keeping the invariant broken.

**Exercise 4.** Why can heapifying a 1-million-element array still be O(n) even though sift-down at the root can be O(log n)?

*Hint:* Very few nodes near the root have large height; most nodes near the leaves move down 0 or only a few levels.

**Exercise 5.** Compare O(n) of bottom-up with O(n log n) of inserting n elements. When does each fit?

*Hint:* Bottom-up when the entire batch is available; repeated push when data arrives incrementally and the heap must stay valid after each addition.

**Exercise 6.** Must an array after heapify be ascending or descending?

*Hint:* No. It only needs to satisfy the parent–child relationship of a min-heap or max-heap.

**Exercise 7.** If two children are equal and tied for largest in a max-heap, must we pick the left child?

*Hint:* No. Picking left or right is equally valid if the comparator treats them as equal; the resulting layout may differ while heap-order remains valid.

**Exercise 8.** Why must we check `right < n` before reading `a[right]`?

*Hint:* The last parent may have only a left child; `right` may exceed the valid array range.

**Exercise 9.** State the loop invariant of `build_max_heap` right before processing index i.

*Hint:* Every subtree rooted at a node with index greater than i is already a max-heap; leaves satisfy this automatically.

**Exercise 10.** If FIFO order is needed among tasks with equal priority, does heapify guarantee preserving input order? What should you do?

*Hint:* No. Add a sequence number to the comparison key to establish deterministic order among equal-priority tasks.

## 17. Key Takeaways

- A binary heap maintains **complete shape** and **heap-order**; a max-heap puts the maximum at the root, a min-heap puts the minimum at the root.
- For a 0-based array, `left = 2i+1`, `right = 2i+2`, `parent = floor((i-1)/2)`.
- Leaves start at index `n//2`; the last internal node is `n//2-1`.
- Bottom-up heapify processes parent nodes from `n//2-1` down to `0`, using sift-down to repair each subtree.
- When processing a node, both subtrees are already heaps; swap with the higher-priority child and continue downward.
- A single sift-down can take O(log n), yet total node height in a complete tree is O(n), so bottom-up heap construction is **O(n)**.
- Sequential insertion of n elements takes O(n log n) worst-case; bottom-up fits when the whole array is already available.
- Iterative in-place build uses O(1) auxiliary space; recursive build uses O(log n) stack space.
- Heapify neither sorts the array nor preserves stability among equal-priority items; use a sequence tie-breaker if FIFO is required.
- Tests should verify both heap-order and element preservation, never comparing the result to a sorted array as if a heap were sorted.

When building a priority queue from a batch of data, look to the leaf boundary and last parent: start at the last parent, repair small subtrees first, and work up to the root. Bottom-up order guarantees every sift-down operates on valid subtrees; total work is linear because most nodes are only a few steps from the leaves.
