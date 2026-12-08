# Distinguishing Heaps from BSTs and Sorted Sequences

## 1. Three Data Organizations, Three Different Goals

Suppose an application manages priority numbers: 4, 9, 7, 15, 12, 10. There are at least three ways to organize this dataset:

- **Heap:** keeps the smallest or largest element in the most accessible position; fits priority queues.
- **Binary Search Tree (BST):** preserves ordering across left subtree, node, and right subtree; fits key-based search and ordered traversal.
- **Sorted array/list:** stores all elements in global order; fits binary search and range scans.

All three can store the same set of values, yet **the invariants they maintain differ**. Consequently, the costs of search, insertion, deletion, min/max retrieval, and range queries also differ.

~~~text
Same set of keys: {4, 7, 9, 10, 12, 15}

MIN-HEAP (level-order array):
[4, 9, 7, 15, 12, 10]

BST:
          9
        /   \
       4     12
        \   /  \
         7 10  15

SORTED ARRAY:
[4, 7, 9, 10, 12, 15]
~~~

In the example, the heap places 4 at the root and only requires parents not to exceed children. The BST orders keys across left/right branches. The sorted array places all elements in order from left to right.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to select appropriate structures. This lesson in the **Heaps and Priority Queues** chapter helps choose properly among heaps, BSTs, and sorted sequences based on an application's query workload.

After this lesson, you can:

1. State the exact invariants of heaps, BSTs, and sorted arrays.
2. Explain why a heap does not maintain global order like a BST or sorted sequence.
3. Compare costs of peek, insert, extract, search, delete, update, and range scan.
4. Distinguish finding min/max from searching for an arbitrary key.
5. Choose structures for priority queues, ordered dictionaries, and range queries.
6. Write Python examples with `heapq`, `bisect`, and a BST.
7. Identify cases needing an extra index or combining multiple structures.

## 2. Heap: Priority at Root, Not Fully Sorted

A **binary heap** is a complete binary tree satisfying the **heap-order property**. It is commonly stored in an array.

There are two main kinds:

- **Min-heap:** each parent's key is less than or equal to each child's key.
- **Max-heap:** each parent's key is greater than or equal to each child's key.

For a min-heap:

\[
key(parent(v))\le key(v).
\]

For a max-heap:

\[
key(parent(v))\ge key(v).
\]

### 2.1. Min-Heap

~~~text
          4
        /   \
       9     7
      / \   /
     15 12 10

Level-order array:
[4, 9, 7, 15, 12, 10]
~~~

Check:

- 4 ≤ 9 and 4 ≤ 7.
- 9 ≤ 15 and 9 ≤ 12.
- 7 ≤ 10.

Thus the smallest element in the entire heap sits at the root: **4**.

### 2.2. A Heap Has No Order Between Siblings

At the root, 9 and 7 are both valid children of 4. A heap does not require the left child to be smaller than the right child; here `9 > 7` is completely valid.

Similarly, a heap does not require every node on the left to be smaller than every node on the right like a BST. It enforces ordering only between **a parent and each direct child**.

The parent–child property implies that in a min-heap, an ancestor is no larger than its descendants along a path. Yet two different branches can interleave values.

~~~text
          4
        /   \
       9     7
~~~

In this diagram, the left subtree has 9 and the right subtree has 7. You cannot conclude that "every left key is smaller than every right key."

### 2.3. Max-Heap

~~~text
          15
        /    \
       12     10
      / \    /
     4   9  7

Array:
[15, 12, 10, 4, 9, 7]
~~~

The largest element sits at the root. Max-heaps are commonly used when extracting the highest priority; min-heaps when extracting the next smallest value.

## 3. BST: Global Order Across Subtree Ranges

A **Binary Search Tree** maintains the invariant:

- Every key in the left subtree is smaller than the node's key.
- Every key in the right subtree is larger than the node's key.
- Duplicate key rules must be specified clearly; examples in this lesson use unique keys.

~~~text
             9
           /   \
          4     12
           \   /  \
            7 10  15
~~~

A BST does not require both subtrees to have equal node counts, yet the ordering relation must hold for the **entire subtree**, not just the two direct children.

### 3.1. Inorder Traversal Produces Ascending Order

In a BST with unique keys, traversing:

1. Left subtree.
2. Current node.
3. Right subtree.

returns keys in ascending order:

\[
4,\ 7,\ 9,\ 10,\ 12,\ 15.
\]

This is a major difference from a heap: **a BST can output all keys in sorted order via inorder traversal**, whereas a heap offers no such guarantee.

### 3.2. BST Height Affects Performance

If a BST is balanced, height h = O(log n), so search/insert/delete are typically O(log n). However, a plain BST does not self-balance:

~~~text
Insert 4, 7, 9, 10, 12, 15 in ascending order:

4
 \
  7
   \
    9
     \
      10
        \
         12
           \
            15
~~~

The tree degenerates into a chain of height n−1. Search and updates take O(n) in the worst case. AVL, Red-Black trees, and other self-balancing BSTs apply extra rules to bound height.

## 4. Sorted Sequence: Order Lives in the Positions

A **sorted array** stores elements in non-decreasing or strictly increasing order depending on the key policy:

~~~text
Index:  0  1  2   3   4   5
Value: [4, 7, 9, 10, 12, 15]
~~~

Each element at position i is no greater than the element at position i+1. Because an array has O(1) random access, we can use **binary search** to locate a key's position in O(log n).

### 4.1. Insertion Trade-Off

To insert 8 between 7 and 9:

~~~text
Before: [4, 7, 9, 10, 12, 15]

After:  [4, 7, 8, 9, 10, 12, 15]
                   <- trailing elements must shift
~~~

Finding the insertion slot takes O(log n), yet shifting elements to open a slot can take O(n). Thus sorted arrays suit read/search-heavy workloads with infrequent or batched updates.

### 4.2. Deletion Also Requires Shifting

Deleting 9 from:

~~~text
[4, 7, 9, 10, 12, 15]
~~~

requires shifting 10, 12, 15 left to close the gap. Finding the slot is O(log n), yet shifting elements is O(n).

## 5. Three Invariants That Cannot Be Conflated

| Structure | Core Invariant | What Is Directly Guaranteed |
| --- | --- | --- |
| **Min-heap** | Parent ≤ each child; complete shape | Min at root |
| **Max-heap** | Parent ≥ each child; complete shape | Max at root |
| **BST** | All left keys < node < all right keys across entire subtrees | Ordered search and sorted inorder traversal |
| **Sorted array** | Elements stored in global sorted order | Binary search and ordered sequential scan |

A heap is not a BST merely because it is a tree. A BST is not a heap merely because its root happens to be the smallest key. An array is not a heap merely because its first element is the minimum.

### 5.1. Same Root Does Not Imply Same Structure

~~~text
Min-heap:
          4
        /   \
       9     7
      / \   /
     15 12 10

BST:
          9
        /   \
       4     12
        \   /  \
         7 10  15
~~~

A min-heap tells us only that root 4 is smallest and parent–child relations hold. A BST tells us key 4 sits in 9's left range, 7 sits between 4 and 9, and so on. Which structure is right depends on the questions the application must answer.

## 6. Operation Comparison Table

Assumptions:

- Heap is an array-backed **binary heap**.
- BST in the balanced column is a self-balancing or expected-balanced tree; unbalanced worst case applies to plain non-self-balancing BSTs.
- Sorted array is a dynamic array maintaining sorted order.
- Keys are unique unless noted otherwise.

| Operation | Binary heap | Balanced BST | Sorted array |
| --- | --- | --- | --- |
| Peek min (min-heap) | **O(1)** | O(log n) without cached min; O(1) with min pointer | **O(1)** at front |
| Peek max (max-heap) | **O(1)** | O(log n) without cached max; O(1) with max pointer | **O(1)** at end |
| Pop min (min-heap) | **O(log n)** | O(log n) to locate/remove min | O(n) to remove front in contiguous array |
| Pop max (max-heap) | **O(log n)** | O(log n) to locate/remove max | **O(1)** if popping last element |
| Insert | O(log n) | O(log n) | O(n) due to shifting |
| Search arbitrary key | O(n) | O(log n) | O(log n) |
| Delete arbitrary key | O(n) to locate + O(log n) repair heap | O(log n) | O(n) |
| Traverse all in order | Not direct; typically O(n log n) via repeated pops | O(n) inorder | O(n) |
| Range scan | Inconvenient; may need O(n) inspection or sorting results | O(log n + k) if balanced | O(log n + k) |
| Build from n elements | **O(n)** via heapify | O(n log n) via sequential inserts; O(n) if built balanced from sorted sequence | O(n log n) for general sort |

In the table, `k` is the number of elements returned in the range.

### 6.1. Note on Extracting Min from a Sorted Array

In a contiguous ascending array, deleting min at the front must shift the remaining n−1 elements left, taking O(n). Conversely, deleting max at the end typically just drops the last element in O(1) in a dynamic array model. If the application only needs to **read min or max**, both are O(1).

A deque or other structure could optimize both ends yet would alter random access and binary search contracts; it would no longer be the standard contiguous sorted array compared here.

### 6.2. Unbalanced BST

If a BST has height h:

- Search/insert/delete: O(h).
- Worst case h=n−1 ⇒ O(n).
- Balanced h=O(log n) ⇒ O(log n).

Never write "BST is always O(log n)" unless the problem specifies self-balancing or input distribution assumptions.

## 7. Finding Min/Max Differs from Searching an Arbitrary Key

This is the most common source of confusion when comparing heaps with BSTs.

### 7.1. Min-Heap

The minimum sits at the root, so:

- Peek min: O(1).
- Pop min: O(log n), because after removing the root we move the last element up and sift down.
- Search arbitrary key: O(n) in general, because a heap does not partition branches by key.

### 7.2. BST

In a BST:

- Min is the leftmost node.
- Max is the rightmost node.
- Searching an arbitrary key branches left or right by comparison.

In a balanced tree, these operations are O(log n). In a degenerate BST, they can be O(n).

### 7.3. Sorted Array

In an ascending array:

- Min is at index 0.
- Max is at index n−1.
- Searching an arbitrary key via binary search is O(log n).
- Scanning all keys within a contiguous range is very convenient.

**Conclusion:** Heaps optimize extracting the priority element at one end; BSTs optimize ordered dictionary operations; sorted arrays optimize positional and range reads when updates are rare.

## 8. Why Can't a Heap Quickly Find an Arbitrary Key?

Consider the min-heap:

~~~text
             2
           /   \
          8     5
         / \   / \
        12  9  7  6
~~~

To search for key 7:

- At root 2, knowing 7 is not smaller than 2 does not tell us whether to prune the left or right branch.
- The left branch might contain 7 or not; the right branch might as well.
- Heap-order lets us prune a branch only when we can prove no node in that branch can hold the target key. In a min-heap, if the current node exceeds the target key then its descendants also exceed it; yet if the current node is smaller than the target key, neither branch can be ruled out.

In the worst case, O(n) nodes must be visited.

Example:

~~~text
             2
           /   \
          8     5
         / \   / \
        12  9  7  6
~~~

Searching for 7 might hit the right branch, while searching for 9 or 12 requires checking the left branch; a heap offers no unique routing like a BST.

## 9. Why Doesn't a BST Get Min/Max as Fast as a Heap?

A BST does not keep the smallest element at the root. In the tree:

~~~text
          9
        /   \
       4     12
        \   /  \
         7 10  15
~~~

To find the minimum, you must follow left children: `9 → 4`. In a large tree, this path has length O(h). If balanced, O(log n); if degenerate, O(n).

You can cache a pointer to the min/max node for O(1) reads, yet inserting or deleting the extremum must update that pointer. The structure still incurs BST invariant and update costs.

## 10. Sorted Sequence: Fast Binary Search, Expensive Updates

Binary search halves the search interval on each comparison:

~~~text
[4, 7, 9, 10, 12, 15]
          ^
        mid=9
~~~

To search for 12:

1. Compare with 9, go to the right half.
2. Compare with 12, found.

Number of comparisons is O(log n). Yet to insert 11, 12 and 15 must shift to open a slot. Fast position lookup does not imply fast insertion.

### 10.1. Sorted Array and Range Queries

To retrieve keys in `[a,b]`:

1. Binary search the first position ≥ a.
2. Scan until key > b.

Cost:

\[
O(\log n+k).
\]

This is a major advantage when data rarely changes and contiguous ranges are queried often.

## 11. Comparing by Workload Type

| Primary Need | Typically Suitable Choice | Reason |
| --- | --- | --- |
| Repeatedly extract highest/lowest-priority job | Heap | O(1) peek, O(log n) insert/extract |
| Search, insert, delete by key and ordered traversal | Self-balancing BST | O(log n) operations, O(n) inorder |
| Mostly static data, frequent search and range scans | Sorted array | O(log n) binary search, O(log n+k) scan |
| Need both lookup by ID and min priority extraction | Hash map + heap | Hash map locates, heap manages priority |
| Need top-k elements | Heap | Retain k elements or extract k times |
| Need median/rank and order queries | Balanced tree with metadata or two heaps | Depends on rank/select operations |

### 11.1. Priority Queue

A scheduler must process the job with the earliest time/smallest priority first:

- Add job: heap insert O(log n).
- Inspect next job: peek O(1).
- Extract next job: extract O(log n).

With a sorted array, reading min at the front is easy, yet deleting the front requires O(n) shifting, and inserting at the right position is also O(n).

### 11.2. Ordered Dictionary

An ID-management application needs:

- Lookup arbitrary ID.
- Insert/delete ID.
- List IDs in ascending order.
- Find next or previous ID.

A self-balancing BST fits better than a heap because it maintains ordering across all keys. A sorted array also works if updates are infrequent.

### 11.3. Rarely Updated Leaderboard

If data is batch-loaded and mainly read afterward, a sorted array or sorted list can be simple and effective. If updates happen continuously, element-shifting costs must be considered.

## 12. Heap Arrays and Index Formulas

Binary heaps usually use arrays because complete shape allows deriving children/parents from indices without storing pointers.

For a 0-based array, a node at index i has:

\[
left(i)=2i+1,\qquad right(i)=2i+2,
\]

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad (i>0).
\]

Example:

~~~text
Array: [4, 9, 7, 15, 12, 10]
Index:  0  1  2   3   4   5

          4(0)
         /    \
       9(1)   7(2)
       / \    /
    15(3)12(4)10(5)
~~~

A heap needs no gaps in the array; this is why the **complete tree** invariant matters for binary heaps.

## 13. Heap Operations and Why They Are O(log n)

With n elements, the height of a complete binary tree is O(log n).

### 13.1. Insert

1. Append element at the end of the array.
2. Sift up: compare with parent and swap when heap-order is violated.
3. Stop when in valid position or at root.

Each step moves up one level, at most O(log n).

### 13.2. Extract Min

1. Save root element to return.
2. Move last array element to root.
3. Pop last slot.
4. Sift down: swap with smaller child if min-heap order is violated.
5. Stop when heap-order holds.

Downward path is at most O(log n).

### 13.3. Heapify

Building a heap from an unsorted array bottom-up achieves **O(n)**, not O(n log n). Nodes near leaves have very few levels to sift; only a few nodes near the root can travel far.

## 14. BST: Height-Dependent Operations

In a BST:

- **Search:** compare with current node, branch left or right.
- **Insert:** find appropriate null slot, attach new node.
- **Delete:** handle leaf, one child, or two children.
- **Inorder:** return all keys in ascending order.

If self-balancing, search/insert/delete take O(log n). In an unbalanced BST, they take O(h), which can be O(n).

### 14.1. Deleting a Node with Two Children

One common approach:

1. Find the inorder successor (smallest node in the right subtree).
2. Replace the deleted node's key/payload with the successor's, or relocate the successor node up.
3. Delete the successor from its old slot; that old slot has at most one child.

This is an order-based operation that a heap does not directly support.

## 15. Sorted Array: Operations and Limits

| Operation | Cost |
| --- | --- |
| Access element at index i | O(1) |
| Search via binary search | O(log n) |
| Get min/max element | O(1) |
| Insert in sorted position | O(n) |
| Delete arbitrary element | O(n) |
| Full scan | O(n) |
| Range scan with k results | O(log n+k) |

Dynamic arrays may need to reallocate and copy everything when capacity fills. Insertion is already O(n) due to shifting; resizing can make a particular insertion even costlier, even though appending at the end of a dynamic array is amortized O(1).

## 16. Python: Same Key Set with Heap, Sorted Array, and BST

The example uses unique keys and Python 3.10+. We use:

- `heapq` for min-heap.
- `bisect` for sorted array.
- A simple BST to illustrate the ordering invariant.

~~~python
import heapq
from bisect import bisect_left, insort


values = [9, 4, 15, 7, 12, 10]

# 1) Min-heap: smallest element is always at index 0.
heap = values.copy()
heapq.heapify(heap)  # O(n)
assert heap[0] == 4

heapq.heappush(heap, 6)  # O(log n)
smallest = heapq.heappop(heap)  # O(log n)
assert smallest == 4

# 2) Sorted array: maintains global order.
ordered = sorted(values)
index = bisect_left(ordered, 10)  # O(log n)
assert ordered[index] == 10

insort(ordered, 6)  # O(n) due to element shifting
assert ordered == [4, 6, 7, 9, 10, 12, 15]

# Range query [7, 12].
lo = bisect_left(ordered, 7)
hi = bisect_left(ordered, 13)
assert ordered[lo:hi] == [7, 9, 10, 12]
~~~

### 16.1. Illustrative BST

~~~python
class BSTNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


def bst_insert(root, key):
    if root is None:
        return BSTNode(key)
    if key < root.key:
        root.left = bst_insert(root.left, key)
    elif key > root.key:
        root.right = bst_insert(root.right, key)
    else:
        raise ValueError("duplicate keys not allowed")
    return root


def bst_contains(root, key):
    node = root
    while node is not None:
        if key == node.key:
            return True
        node = node.left if key < node.key else node.right
    return False


def bst_inorder(root):
    if root is not None:
        yield from bst_inorder(root.left)
        yield root.key
        yield from bst_inorder(root.right)


root = None
for value in values:
    root = bst_insert(root, value)

assert bst_contains(root, 10)
assert not bst_contains(root, 99)
assert list(bst_inorder(root)) == [4, 7, 9, 10, 12, 15]
~~~

**Note:** This is a non-self-balancing BST. Under adverse insertion orders, it can degenerate and operations become O(n). Do not take this small example as an O(log n) guarantee.

## 17. Searching and Deleting an Arbitrary Element in a Heap

Heaps optimize root access, not arbitrary-value lookup.

### 17.1. Search

Without an auxiliary index, `contains(x)` may have to scan the entire heap array: O(n).

### 17.2. Deleting an Element by Index

If index i is already known:

1. Replace element i with the last element.
2. Drop the last element.
3. If the new element violates order with its parent, sift up; if it violates order with children, sift down.

Restoring heap-order costs O(log n). Yet if only **value x** is known, finding its index first typically takes O(n).

### 17.3. Index Map

An application needing priority updates by task ID can maintain:

- Heap storing `(priority, task_id)`.
- Hash map `task_id → heap_index`.

Every swap inside the heap must update the map. Then locating a task by ID is expected O(1), followed by priority change and sift up/down in O(log n). The trade-off is greater implementation complexity and keeping the map/heap invariants synchronized.

## 18. Updating Keys/Priorities: Three Different Structures

Suppose an element's priority changes from 30 down to 5:

- **Heap:** must know element position, update key, then sift up in a min-heap. Without an index map, finding the element first can take O(n).
- **BST:** changing the key invalidates ordered position; typically delete old key then insert new key, each taking O(h).
- **Sorted array:** locate old position, delete and shift elements, then re-insert at new sorted position; total O(n).

Never mutate key values directly inside a heap or BST while skipping invariant restoration. Key changes can leave an element in an invalid position.

## 19. Ordered Traversal and Retrieving Multiple Smallest Elements

### 19.1. BST

Inorder returns all n keys in sorted order in O(n). If balanced and only the k smallest keys are needed, an inorder traversal can stop after k outputs, taking roughly O(log n+k) using a stack starting from the minimum.

### 19.2. Sorted Array

The sequence is already sorted; getting the k smallest elements reads the first k items in O(k) without re-sorting.

### 19.3. Heap

A heap lacks global order. Calling `heappop` k times returns the k smallest elements in order, costing O(k log n) for a heap of size n (standard bound). If all n elements are needed ascending, pop n times in O(n log n) or run heapsort.

Never slice `heap[:k]` and assume those are the k smallest elements; subsequent slots in a heap array are not necessarily sorted.

## 20. Structure-Selection Scenarios

### 20.1. Job Scheduler

Requirement: always process the job with the earliest deadline or highest priority first; new jobs can arrive anytime.

**Choose a heap** because:

- Insert O(log n).
- Peek next O(1).
- Extract next O(log n).

If arbitrary cancellation by ID is needed, combine a hash map and an index map.

### 20.2. Product Catalog with Price Range Queries

Requirement: lookup by product code, list prices in `[a,b]`, retrieve next product in price order.

**Choose a self-balancing BST** or sorted array depending on update frequency:

- Frequent inserts/deletes: self-balancing BST.
- Rare updates, frequent reads: sorted array.
- A heap is unsuitable as a price-range index because it lacks global order.

### 20.3. Cache Evicting the Smallest Element

If eviction policy always removes the element with the smallest timestamp/priority, a min-heap fits. If lookup and deletion by key are also needed, pair with a hash map to locate entries.

### 20.4. Top-k

To find the k largest elements in an n-element stream, maintain a **min-heap of size k**:

- Load the first k elements.
- For each new element, if larger than the root, replace the root and sift down.
- At the end, the heap holds the k largest elements.

Cost is O(n log k), space is O(k). A sorted array can hold k elements yet each insert can take O(k); a balanced BST is also an option if extra ordered operations are required.

## 21. Mini Project: Choosing Structures for a Dispatch Console

**Context:** A system manages a list of tasks. Each task has `task_id`, `priority`, and `created_at`. The team needs to support three views:

1. **Next task:** extract the highest-priority task (smallest priority).
2. **Task lookup:** find a task by `task_id`.
3. **Priority range:** list tasks with priority in `[low, high]` in ascending order.

No single structure optimizes all three requirements alone.

### 21.1. Design A — Heap Only

- Heap holds `(priority, sequence, task_id)` for priority processing; `sequence` keeps ties stable.
- Fast peek and pop.
- Arbitrary `task_id` lookup and priority range queries are inconvenient.
- A `task_id → heap position` hash map can be added for updates/cancellations.

### 21.2. Design B — Balanced BST Only

- Key can be `(priority, sequence)` to establish unique order.
- Min sits at the leftmost node.
- Inorder yields tasks by priority.
- Range queries are convenient.
- Lookup by `task_id` requires a secondary index unless searching by priority.

### 21.3. Design C — Sorted Array

- Binary search locates priorities and ranges.
- Reading min at the front is O(1).
- Insert/delete requires O(n) shifting, unsuitable if tasks arrive continuously at high rates.

### 21.4. Suggested Combined Design

A system can use:

- **Heap** for next task.
- **Hash map** for lookup by `task_id`.
- **Balanced BST or sorted index** for priority ranges.

With multiple index copies, treat every update as a logical transaction: changing priority must update the heap, map, and index tree consistently. Never leave one structure reporting the new priority while another retains the old priority.

### 21.5. Completion Criteria

The project succeeds when:

- Tie-breaking for equal priorities is explicitly specified.
- Why a heap cannot replace a range index is clearly explained.
- Costs of insert, pop, lookup, and range query are compared.
- If using multiple structures, a synchronized update procedure exists.
- Tests cover duplicate priorities, priority updates, task cancellation, and empty heaps.

## 22. Common Reasoning Mistakes

| Wrong Claim | Correct Fact |
| --- | --- |
| Heaps are always sorted | Heaps only maintain parent–child order |
| Left child in a heap is smaller than right child | No such requirement |
| Searching an arbitrary key in a heap is O(log n) | Typically O(n) unless a secondary index exists |
| BST is always O(log n) | Only when kept balanced or under suitable input assumptions |
| Sorted array insertion is O(log n) via binary search | Finding slot is O(log n), shifting elements is O(n) |
| First heap element is min and rest are ascending | Only the root is guaranteed min; the rest lack global order |
| Taking the first k elements of a heap array yields top-k | Must use heap operations or an appropriate algorithm |
| Heaps and BSTs are both trees so they are interchangeable | Their invariants and optimal queries differ |
| Sorted arrays always beat BSTs because binary search is fast | Array updates incur O(n) shifting |
| Priority can be mutated directly in a heap | Heap-order must be restored, usually via sift up/down |

## 23. Practice Exercises and Hints

### Exercise 1 — Identifying Invariants

Given array `[3, 8, 5, 12, 10, 9]`, can it be a min-heap? Is it a sorted array?

**Hint:** It can be a min-heap because every parent is no larger than its children; it is not a sorted array because 8 > 5.

### Exercise 2 — Searching Arbitrary Key in a Heap

Why can't a heap use binary search to find key 17 like a sorted array?

**Hint:** There is no global left/right ordering; only parent–child relations are known.

### Exercise 3 — Min and Max

In a min-heap, which operation retrieves min quickly? Can we retrieve max in O(1)?

**Hint:** Min is at the root in O(1); max can sit at any leaf, typically requiring checking up to O(n) leaves.

### Exercise 4 — Degenerate BST

Insert 1,2,3,4,5 in order into a plain BST. What is the height in edges? How many steps to find 5?

**Hint:** h=4; finding 5 visits 5 nodes, O(n).

### Exercise 5 — Sorted Array Insertion

Insert 13 into `[2,5,8,10,15,20]`. Finding the insertion slot takes O(log n); how many elements shift in a contiguous array?

**Hint:** Insert before 15; shift 15 and 20, i.e. two elements in this example. Worst case shifts O(n).

### Exercise 6 — Range Query

A sorted array has n elements and a query returns k elements in `[a,b]`. Asymptotic cost?

**Hint:** O(log n+k).

### Exercise 7 — Inorder

Why does BST inorder traversal yield ascending output while heap preorder traversal has no such guarantee?

**Hint:** BST maintains left < node < right key ranges; a heap maintains only parent–child order.

### Exercise 8 — Continuous Min Extraction

Compare extracting and removing min in a min-heap vs. a sorted array.

**Hint:** Heap takes O(log n) each time; a sorted array reads min in O(1) yet deleting the front requires O(n) shifting.

### Exercise 9 — Build Heap

Why can bottom-up heapify be O(n), while inserting n elements individually can be O(n log n)?

**Hint:** Most nodes are near leaves with very small sift heights; total work across levels is O(n).

### Exercise 10 — Finding Max in a Min-Heap

If a min-heap has n elements, where do candidates for max reside? General cost?

**Hint:** Max resides at a leaf; up to O(n) leaves must be inspected.

### Exercise 11 — Priority Update

A task at index i in a min-heap has its priority decreased. What must happen after updating the value?

**Hint:** Sift up; if priority increases, typically sift down. Update the index map if one exists.

### Exercise 12 — Finding Task by ID

Why is a heap paired with a `task_id → heap_index` hash map useful?

**Hint:** Hash map locates the task in expected O(1), then heap repair takes O(log n).

### Exercise 13 — Leaderboard Structure

A leaderboard updates continuously and needs rank/score-range queries. Is a heap alone enough?

**Hint:** Inconvenient for rank/range; consider a balanced tree with order-statistic metadata or a sorted index.

### Exercise 14 — Same Root, Different Invariant

A tree has root 1 and every parent ≤ child. Is that enough to conclude it is a BST?

**Hint:** No. You must check full left/right subtree key ranges.

### Exercise 15 — Sorted Sequence and Append

If inserting a key larger than all existing keys at the end of a sorted array, what can the cost be? What if inserting into the middle?

**Hint:** Appending at the end can be amortized O(1) if capacity allows; inserting in the middle requires O(n) shifting.

### Exercise 16 — Top-k

To retain the 10 highest scores in a stream of one million scores, what heap size and approximate complexity should be used?

**Hint:** Min-heap of size 10; O(n log 10), space O(10).

### Exercise 17 — Duplicate Keys

A priority queue has many tasks sharing the same priority. How do you ensure stable order among them?

**Hint:** Add an increasing sequence number to the tuple `(priority, sequence, task_id)`.

### Exercise 18 — Balanced BST

If a problem mentions only "BST" without specifying AVL/Red-Black or balancing, can you claim O(log n) search?

**Hint:** No; worst case is O(n).

### Exercise 19 — Choosing a Structure

An application needs frequent inserts, always pops min, and rarely searches arbitrary keys. What should you choose?

**Hint:** Min-heap.

### Exercise 20 — Combined Design

An application needs pop min, lookup by ID, and range queries by priority. Propose combined structures and state the update risk.

**Hint:** Heap + hash map + balanced BST/sorted index; all indices must update synchronously whenever priority changes or a task is deleted.

## 24. Selection Checklist and Summary

Before choosing a heap, BST, or sorted array, ask:

1. **Primary query:** get min/max, search arbitrary key, or fetch a range?
2. **Update frequency:** continuous inserts/deletes or nearly static data?
3. **Ordering needed:** only the next priority item, or all data ordered?
4. **Arbitrary key search:** is fast lookup of an arbitrary key needed?
5. **Range query:** do keys in `[a,b]` need to be listed?
6. **Height:** is the BST self-balancing or can it degenerate?
7. **Heap type:** min-heap or max-heap?
8. **Tie-breaking:** by what rule are equal-priority elements handled?
9. **Key updates:** is an index map needed to locate elements in the heap?
10. **Memory:** contiguous array or pointer-linked nodes?
11. **Multiple requirements:** should a heap be paired with a hash map or index tree?
12. **Invariants:** does every operation preserve heap-order, BST-order, or sorted order?

### Key Points to Remember

- **Heap:** parent–child ordered; min/max at root; does not sort all keys.
- **BST:** left subtree smaller than node, right subtree larger; inorder yields ascending order.
- **Sorted array:** all elements stored in order; O(log n) binary search, yet O(n) mid-array insert/delete.
- Heaps fit **priority queues**; balanced BSTs fit **ordered dictionaries**; sorted arrays fit **read-heavy, update-light, and range-scan workloads**.
- Do not confuse finding a slot with inserting: O(log n) binary search does not make array shifting O(log n).
- Do not confuse finding min with finding an arbitrary key: heaps excel at the former, while the latter is typically O(n).
- If an application needs multiple query types, combine multiple structures and keep them synchronized.

**Conclusion:** Heaps, BSTs, and sorted sequences can all store the same set of keys while maintaining different invariants. Heaps prioritize retrieving min/max, BSTs maintain order for key-based search and traversal, and sorted arrays support binary search and range scans with high update costs. Start from the queries the application genuinely needs, then choose the structure whose invariant directly supports them; when multiple goals coexist, consider combining indices rather than expecting one structure to optimize every operation.
