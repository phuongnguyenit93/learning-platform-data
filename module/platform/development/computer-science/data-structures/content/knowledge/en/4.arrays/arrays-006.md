# Ordered Arrays vs. Unordered Arrays

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** course, arrays form the foundation for understanding element layout, indexed access, and the tradeoff between searching and updating. For the same collection of values, **maintaining elements in a sorted order** versus **leaving them in arbitrary positions** can significantly change the complexity of search, insertion, and deletion.

This lesson belongs to the **Arrays** chapter and focuses on two ways of organizing data:

- **Ordered (sorted) array:** elements are arranged according to a defined key and comparison relation, such as ascending by score.
- **Unordered (unsorted) array:** imposes no key-sorting requirement; elements may appear in any position permitted by the data contract.

We will specify the invariants to maintain, write the algorithms, compute time and space costs, and choose representations suited to query/update workloads. This reasoning also carries over to linked lists, stacks, queues, hash tables, trees, heaps, and graphs.

## 1. What Does "Ordered" Mean?

The word **order** can refer to two different things:

1. **Positional order:** elements at indices 0, 1, 2, …; traversing from start to end produces a well-defined sequence.
2. **Sorted order by key:** the sequence obeys `a[0] <= a[1] <= ... <= a[n-1]` or another comparison order.

**"Unordered array" in this lesson means only unsorted by key.** It still has index positions, can still preserve insertion order, and still supports indexed access. For example, `[8, 3, 7, 1]` is a well-defined sequence that is not sorted ascending.

Suppose two arrays hold the same numbers `4, 1, 7, 3, 4`:

```text
Unsorted array:
Index    0   1   2   3   4
       [ 4 | 1 | 7 | 3 | 4 ]

Sorted ascending array:
Index    0   1   2   3   4
       [ 1 | 3 | 4 | 4 | 7 ]
```

Both have five elements and can sit in contiguous buffer slots. The difference lies in the **invariant** the structure must guarantee, not in the two array types using fundamentally different kinds of memory.

### 1.1. Specifying the Invariant for an Ordered Array

For an ascending array of `n` elements, the fundamental invariant is:

```text
For all i satisfying 0 <= i < n - 1:
    a[i] <= a[i + 1]
```

If sorted by a key `key(x)`, the condition becomes:

```text
key(a[i]) <= key(a[i + 1])
```

For example, a list of records might be sorted ascending by `score`, or descending by `created_at`. Order must be defined clearly: ascending or descending, which field is compared, and how equal keys are handled. For composite elements, a consistent comparison rule is required; if incomparable values appear in an unexpected way, sorting and search algorithms can fail or yield undefined results under the specification.

**Unordered arrays do not maintain this condition.** Their invariants still cover size, valid indices, existing elements, and possibly application-specific rules such as unique IDs.

### 1.2. Fixed vs. Dynamic Arrays Is an Orthogonal Classification

- **Fixed array:** fixed capacity, such as `int values[10]` in C. Inserting when full requires a rejection policy or allocating a new storage region.
- **Dynamic array:** can grow or shrink its logical element count, such as Python's `list`; when internal capacity runs out, it may reallocate.

A fixed array **can be sorted or unsorted**; the same holds for dynamic arrays. In the Python examples below, `list` is a **dynamic array**, and both organizations use this same type to isolate the effects of maintaining sorted order.

## 2. Why Does Sorting Speed Up Searching?

### 2.1. Linear Search in an Unordered Array

Given `[8, 3, 7, 1, 9]`, to find `7` without sorting information, we check from left to right:

```text
[8, 3, 7, 1, 9]
 ^           compare with 8 → not found
    ^        compare with 3 → not found
       ^     compare with 7 → found at index 2
```

Python code:

```python
def linear_find(values: list[int], target: int) -> int:
    """Return first matching index, or -1 if absent."""
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1

print(linear_find([8, 3, 7, 1, 9], 7))  # 2
print(linear_find([8, 3, 7, 1, 9], 4))  # -1
```

In the worst case, all `n` elements must be inspected: **O(n) time**, O(1) auxiliary space. Best case is O(1) when the target is at the front. Without an ordering assumption, encountering a value greater than target is not enough to stop because target may appear later.

### 2.2. Binary Search in a Sorted Array

Given the ascending array `[1, 3, 4, 4, 7, 8, 9]`, to find `7`, we inspect the middle element. If the middle value is less than 7, the entire left part including the middle cannot match; if greater than 7, discard the corresponding right part.

```text
a = [1, 3, 4, 4, 7, 8, 9]
     0  1  2  3  4  5  6

Find 7:
Interval [0, 7): mid 3 → a[3] = 4 < 7 → discard [0, 4)
Interval [4, 7): mid 5 → a[5] = 8 > 7 → discard [5, 7)
Interval [4, 5): mid 4 → a[4] = 7 → found
```

Each step eliminates roughly half the candidate indices. After roughly `log₂(n)` steps, only one position remains or we know for certain it is absent: **O(log n) time**, O(1) auxiliary space when iterative.

**Mandatory precondition:** data must be sorted under the **exact same comparison rule** used by the search algorithm. Running binary search directly on an unsorted array is algorithmically incorrect, even if a few test inputs happen to return the right answer.

### 2.3. Finding the First Position via Lower Bound

When equal elements exist, a "return as soon as matched" binary search can return any matching index. A more useful specification is often:

> Return the **smallest index** `i` such that `a[i] >= target`. If all elements are less than `target`, return `len(a)`.

That is the **lower bound** operation:

```python
def lower_bound(a: list[int], target: int) -> int:
    """a must be sorted ascending; return first index with a[i] >= target."""
    lo, hi = 0, len(a)  # Examining half-open interval [lo, hi).
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo

a = [1, 3, 4, 4, 4, 7, 9]
print(lower_bound(a, 4))   # 2
print(lower_bound(a, 5))   # 5
print(lower_bound(a, 10))  # 7 (insertion position at end of array).
```

In each iteration, the algorithm preserves the condition: elements before `lo` are all strictly less than target; elements from `hi` onward are all greater than or equal to target, given the initial sorted assumption. When `lo == hi`, the boundary position is determined.

To find an actual matching element, check the bound and value:

```python
def sorted_find(a: list[int], target: int) -> int:
    index = lower_bound(a, target)
    if index < len(a) and a[index] == target:
        return index
    return -1

print(sorted_find([1, 3, 4, 4, 7], 4))  # 2
print(sorted_find([1, 3, 4, 4, 7], 5))  # -1
```

If the array is sorted **descending**, the comparison inside binary search must also be reversed accordingly. Do not use the ascending `lower_bound` code above on a descending sequence.

## 3. Inserting Elements: The Cost of Maintaining Order

### 3.1. Unordered Array

If we only need to add a value without caring about sorted position, we can append at the end:

```python
items = [8, 3, 7]
items.append(1)
print(items)  # [8, 3, 7, 1]
```

In a dynamic array whose `capacity` grows under an appropriate policy, `append` takes **amortized O(1)**. An individual call may take O(n) if a larger buffer must be allocated and elements copied. In a fixed-capacity array with room remaining, writing to the empty slot at the end takes O(1).

**If the specification requires inserting at a specific index while preserving the relative order** of old elements, an unsorted array still has to shift elements after that index: O(n) in the worst case. The O(1) advantage here relies on **being allowed to append at the end**.

### 3.2. Ordered Array

Suppose the ascending array is `[1, 3, 7, 9]`. Adding `5` must place it between `3` and `7`:

```text
Initial:        [1, 3, 7, 9]
Find spot:            ^
Shift right:    [1, 3, _, 7, 9]
Write new num:  [1, 3, 5, 7, 9]
```

Finding the spot via binary search takes only O(log n), yet **shifting elements right** can cost O(n). Hence, inserting into a sorted array has **O(n) worst-case time**; do not call the whole operation O(log n).

In Python, the `bisect` module provides `insort_left`:

```python
from bisect import insort_left

sorted_values = [1, 3, 7, 9]
insort_left(sorted_values, 5)
print(sorted_values)  # [1, 3, 5, 7, 9]
```

`insort_left` locates the insertion position via binary search and then inserts into the `list`. Shifting cost dominates, giving **O(n)**. If the new value is at least as large as the last element and only needs to be appended, the operation can be amortized O(1); however, you must verify that order condition before doing so.

### 3.3. Multiple Elements with the Same Key

If an array permits duplicate values, e.g., `[1, 4, 4, 7]`:

- **Insert to the left of the equal group:** use `bisect_left` / `insort_left`.
- **Insert to the right of the equal group:** use `bisect_right` / `insort_right`.

Both maintain a non-decreasing array. However, if each element is a record and the application requires **preserving insertion chronological order** among equal-key records, you must specify the insertion side (usually the right) or use a tie-breaking secondary key such as `(score, sequence_id)`. Never assume duplicate-handling policy is automatic just because an array is sorted.

## 4. Deleting Elements: Preserve Position or Swap?

### 4.1. Deleting from a Sorted Array

Given `[1, 3, 5, 7, 9]`, to delete `5`, find its position (O(log n)) and shift `7, 9` left (O(n) worst case):

```python
from bisect import bisect_left

def remove_one_sorted(a: list[int], target: int) -> bool:
    """Delete one occurrence of target; a must be sorted ascending."""
    i = bisect_left(a, target)
    if i == len(a) or a[i] != target:
        return False
    a.pop(i)  # Shift subsequent elements to the left.
    return True

values = [1, 3, 5, 5, 7]
print(remove_one_sorted(values, 5))  # True
print(values)                        # [1, 3, 5, 7]
```

Deleting the last element can be O(1), while deleting an arbitrary element has an O(n) upper bound. To delete **all** duplicate occurrences, locate both bounds with `bisect_left` and `bisect_right` and delete the slice; total cost still depends on the number of elements shifted.

### 4.2. Deleting from an Unsorted Array While Preserving Positional Order

For `items = [8, 3, 7, 1]`, deleting at index 1 via `items.pop(1)` yields `[8, 7, 1]`. Elements after index 1 must shift left. Worst-case cost is **O(n)**.

Key takeaway: **"unsorted by value" does not automatically mean "allowed to scramble positional order"**. If the data is an event log, insertion order can still carry business meaning; remaining order must then be preserved.

### 4.3. Fast Deletion by Swapping with the Last Element

If the application **does not need to preserve positional order**, you can copy the last element into the deleted slot and drop the last slot. Once **the index to delete is known**, this takes O(1) in a dynamic array like Python's `list`:

```python
def remove_at_unordered(a: list[int], index: int) -> int:
    """O(1) deletion when index is known; does not preserve positional order."""
    if index < 0 or index >= len(a):
        raise IndexError("Index out of range")

    removed = a[index]
    last = len(a) - 1

    if index != last:
        a[index] = a[last]
    a.pop()
    return removed

a = [8, 3, 7, 1]
print(remove_at_unordered(a, 1))  # 3
print(a)                          # [8, 1, 7]
```

**Limits of this trick:**

1. If you only know the **value to delete** without its index, you must first search linearly in O(n) in an unsorted array.
2. The last element moves to the deleted position. If another hash table maintains an `id -> index` mapping, you must update the moved element's index, or the secondary index becomes wrong.
3. Do not use this strategy on a sorted array if it breaks the sorting invariant, or when the API requires preserving remaining order.

## 5. Complexity Comparison Table

Suppose `n` is the element count, the ordered array is sorted **ascending**, and comparing two keys takes O(1). Costs below apply to standard arrays or dynamic arrays; they exclude complex key-construction costs or external API calls.

| Operation | Unordered Array | Ordered Array | Condition |
|---|---:|---:|---|
| Read element by index `i` | O(1) | O(1) | Valid index. |
| Find one value by key | O(n) | O(log n) | Ordered array must be sorted under the comparison rule. |
| Find `k` elements matching key | O(n) for full scan | O(log n + k) to find bounds and read group | Duplicates sit contiguously when sorted by key. |
| Append at end | O(1) amortized | O(1) amortized **if** key ≥ last element | Otherwise ordered array must insert in sorted spot. |
| Insert an arbitrary value | O(1) amortized if appending at end is allowed | O(n) worst case | Ordered array must shift elements after insertion point. |
| Insert at index `i` preserving old element order | O(n) | O(n), plus must satisfy sorted position | Shifts elements. |
| Delete by index, preserving remaining order | O(n) | O(n) | Shifts tail. |
| Delete by index, **reordering allowed** | O(1) via swap-with-last | Not arbitrarily applicable | Last element may move. |
| Delete by value | O(n) to find, then O(1) if swap-delete allowed | O(log n) search + O(n) shift | Ordered total upper bound stays O(n). |
| Get min or max | O(n) | O(1) | Non-empty ordered array; read ends. |
| Key range query returning `k` results | O(n + k) scanning and building output | O(log n + k) | For contiguous index output, copying `k` results costs O(k). |
| Convert unsorted array to sorted array | O(n log n) worst-case bound with standard comparison sort | Unneeded if invariant already holds | Actual sort cost depends on input/implementation. |

Memory to store the **logical contents** of both is typically **O(n)**; if a dynamic array reserves `capacity >= n`, the buffer may use O(capacity). Being "sorted or not" itself does not force adding a secondary index. However, a specific sorting algorithm may require temporary memory.

The amortized O(1) dynamic array growth figures rely on an **appropriate capacity growth policy**. A single reallocation can cost O(n); never claim every `append` is guaranteed O(1) in the worst case.

## 6. Range Queries and Duplicates: The Advantage of Order

Suppose we manage a list of scores:

```text
scores = [42, 50, 60, 60, 60, 72, 80, 95]
```

To fetch all scores in `[60, 80]`, since the array is sorted, we find:

- First index with value **>= 60** using `bisect_left`.
- First index with value **> 80** using `bisect_right`.

Then read the contiguous range between the two indices:

```python
from bisect import bisect_left, bisect_right

scores = [42, 50, 60, 60, 60, 72, 80, 95]
start = bisect_left(scores, 60)
end = bisect_right(scores, 80)

print((start, end))     # (2, 7)
print(scores[start:end])  # [60, 60, 60, 72, 80]
print(end - start)       # 5 elements in range.
```

Finding the two boundaries takes O(log n), copying the `k` result elements takes O(k), totaling **O(log n + k)** time and O(k) output space. If we only need to **count** elements in the range, `end - start` takes O(log n) time and O(1) auxiliary space.

In an unsorted array, every element must be tested to filter: O(n) time, or O(n + k) if counting output construction separately; output space is O(k). When `k` is close to `n`, outputting all matching data still takes Ω(k) time no matter how fast boundary lookup is.

### 6.1. Duplicate Values: Find *One* or Find *All*?

In `[2, 4, 4, 4, 7]`, a basic binary search might return index 1, 2, or 3 unless the position is specified. `bisect_left` and `bisect_right` provide **exact boundaries**:

```python
from bisect import bisect_left, bisect_right

a = [2, 4, 4, 4, 7]
first = bisect_left(a, 4)   # 1
after_last = bisect_right(a, 4)  # 4
count = after_last - first  # 3
```

This illustrates that **output specification** matters just as much as algorithmic complexity: "find any 4" differs from "find the first 4" or "count all 4s".

## 7. The Cost of Maintaining an Ordered Array

Sorting enables fast search, yet it is not free.

### 7.1. Initial Build and Subsequent Insertions

Given `n` unsorted elements, two common strategies exist:

- **Build once by sorting:** construct the array and sort by key; with common comparison sorts, worst-case bound is O(n log n).
- **Insert elements one by one into a sorted array:** locate each insertion spot and shift elements. Repeatedly inserting near the front can bring total work for `n` insertions to **O(n²)**.

Creating an unsorted array from `n` input values also takes O(n) to store them; **the benefit of an unsorted array** lies in skipping the sort step and not having to maintain a sorting invariant on every update.

For **read-heavy, update-light** workloads, paying O(n log n) once to sort is often worthwhile. For **frequent writes at arbitrary positions**, the O(n) shifting cost per write can dominate.

### 7.2. Batching Updates Then Sorting/Merging

Suppose an existing sorted array of length `n` receives `k` new elements:

1. **Insert one by one:** calling `insort` k times has a worst-case bound of O(kn + k²) as the array grows and elements shift.
2. **Batch:** sort the `k` new elements in O(k log k), then merge the two sorted sequences in O(n + k). Total **O(k log k + n + k)**, requiring O(n + k) memory for the merged result if creating a new array.

Example:

```python
from heapq import merge

already_sorted = [1, 4, 8, 10]
new_batch = [9, 2, 4]

combined = list(merge(already_sorted, sorted(new_batch)))
print(combined)         # [1, 2, 4, 4, 8, 9, 10]
print(already_sorted)   # [1, 4, 8, 10] unchanged.
```

For tiny batches, immediate insertion can be simple and fast enough. For large batches where delayed visibility in the sorted copy is acceptable, batch-and-merge avoids shifting the same old elements repeatedly.

### 7.3. Mutating a Key Is Also an Order Update

Suppose an array of records is sorted by `score`. If records are **mutable** objects, modifying `score` directly through another reference can make the array **no longer sorted**, even though element count and object positions have not changed:

```python
players = [
    {"id": "A", "score": 10},
    {"id": "B", "score": 20},
    {"id": "C", "score": 30},
]

players[0]["score"] = 99  # Ascending invariant by score is broken.
print([p["score"] for p in players])  # [99, 20, 30]
```

In this case, binary search by `score` **is no longer valid**. Remedies depend on the API: remove the record and reinsert it in position, manage records via immutable values, or re-sort the array when needed. You must also consider ID index tables if the application maintains an external index alongside the array.

An unsorted array does not need to preserve key order when `score` changes. However, it must still uphold other application invariants such as unique IDs, valid value ranges, or object ownership.

## 8. When Element Count Is Very Large, Is Order Worth Maintaining?

Suppose there are `n` values, and the system executes `q` key search queries and `u` insertions/deletions:

- **Unsorted:** each search is O(n); end append is amortized O(1), and deletion at a known index can be O(1) if reordering is allowed.
- **Sorted:** pays initial build/sort cost, each search is O(log n), yet most arbitrary updates can be O(n) due to shifting.

A simple model, purely to compare **asymptotic magnitude**, is:

```text
Unsorted:
    T ≈ O(n) build + q × O(n) search
        + u × O(1) update at known position, reordering allowed

Sorted:
    T ≈ O(n log n) initial sort + q × O(log n) search
        + u × O(n) insert/delete at arbitrary position
```

Here `n` is treated as roughly fixed to see the trend; in practice `n` varies across operations, updates must include the cost of locating the element, and some unsorted updates may need O(n) to find a key. Those details must be added before using the model to predict performance.

**Note:** Big-O analysis describes growth rate with input size and does not by itself give an exact break-even point. CPU caches, element size, loop structure, key extraction, query distribution, and allocation policy all affect measured timings.

### 8.1. Three Decision Scenarios

**Scenario A — Continuously written event log.** Data must retain occurrence order and mostly appends at the end. An array unsorted by *event value* fits; use amortized O(1) `append`. Calling it "unsorted" does not permit arbitrarily using swap-with-last to delete an event when chronological order is a business requirement.

**Scenario B — Scoreboard needing range queries.** Queries like "list scores from 80 to 90" occur very frequently, while scores update only periodically. An array sorted by score finds both bounds in O(log n) and returns `k` results in O(k). Changes can be batched and merged or re-sorted periodically.

**Scenario C — Active ID set with continuous additions/removals.** If order is unneeded and an ID → index map exists, an unsorted array supports O(1) swap-with-last deletion once the index is found, alongside updating the moved element's map entry. If IDs are searched frequently **without a secondary index**, O(n) linear search can become the bottleneck.

## 9. When to Consider Other Data Structures

Ordered and unordered arrays are just two design options:

| Primary Need | Option to Consider | Reason |
|---|---|---|
| Fast indexed access, contiguous memory, sequential scan | Array or dynamic array | O(1) indexed access; exploits memory locality. |
| Heavy key lookups, frequent adds/deletes, no order needed | Hash table | Key lookup/insert/delete typically expected O(1) under suitable conditions, trading hash index and rehash cost. |
| Maintain key order with frequent searches and updates | Self-balancing search tree | Key search/insert/delete typically O(log n), avoiding shifting the whole array. |
| Repeatedly extract min/max and insert new elements | Heap / priority queue | Top access O(1), push/pop top O(log n); unsuitable for O(log n) arbitrary key search without extra indexing. |
| Insert/delete at known node in a linked structure | Linked list | O(1) relinking at a known position; positional lookup is typically O(n). |
| Operations restricted to ends under LIFO/FIFO | Stack / queue / deque | Narrow operation interface, easy to maintain business order. |
| Data models relationships among many entities | Graph | Adjacency list / adjacency matrix represents edges and vertices; choice depends on density and queries. |

"Fast search" does not automatically imply sorting an array. If only exact key lookups are needed under frequent mutations, a hash table may make more sense. If both order and fast updates are required, a balanced tree may fit. Conversely, a sorted array shines on read-heavy workloads, especially range queries and sequential scans.

## 10. A Complete Python Test Script

The following example combines the core operations: linear search on an unsorted array, binary search on a sorted array, order-preserving sorted insertion, and swap-deletion:

```python
from bisect import bisect_left, insort_left

def find_unordered(a: list[int], target: int) -> int:
    for i, value in enumerate(a):
        if value == target:
            return i
    return -1

def find_ordered(a: list[int], target: int) -> int:
    i = bisect_left(a, target)
    return i if i < len(a) and a[i] == target else -1

def delete_unordered_at(a: list[int], i: int) -> int:
    if not 0 <= i < len(a):
        raise IndexError("index out of range")
    removed = a[i]
    a[i] = a[-1]
    a.pop()
    return removed

unordered = [7, 1, 4, 9, 4]
ordered = sorted(unordered)

assert ordered == [1, 4, 4, 7, 9]
assert find_unordered(unordered, 4) == 2
assert find_ordered(ordered, 4) == 1
assert find_ordered(ordered, 6) == -1

insort_left(ordered, 6)
assert ordered == [1, 4, 4, 6, 7, 9]

removed = delete_unordered_at(unordered, 1)
assert removed == 1
assert unordered == [7, 4, 4, 9]

assert all(ordered[i] <= ordered[i + 1]
           for i in range(len(ordered) - 1))
```

In `delete_unordered_at`, deleting the last element itself still works: it assigns the last value to itself and then calls `pop()`. With no order-preservation requirement, this is valid.

If an **external index** points to positions in `unordered`, you must update that index for the moved element after every swap. The assertions above verify specific operation outcomes; they do not replace verifying the full API contract and invariants across all inputs.

## 11. Common Mistakes

1. **Confusing "unsorted" with "having no positional order".** An unsorted array still has indices and may need to preserve chronological order during traversal.
2. **Using binary search when data is not sorted.** The algorithm depends on an ascending/descending invariant; without the precondition, results are unreliable.
3. **Ignoring shifting cost during insertion.** Locating the spot is O(log n), yet `list.insert` may move O(n) elements.
4. **Claiming unsorted array deletion is always O(1).** True only when the index is known and swap-with-last is allowed; finding the index or preserving order can be O(n).
5. **Failing to specify duplicate-key handling.** Distinguish any match, first match, last match, and all matches.
6. **Mutating a sort key via an alias.** Changing a key field can break array order without calling any insert/delete operation.
7. **Equating a fixed array with a sorted array.** Capacity and sorting invariants are two distinct properties.
8. **Forgetting rebuild costs.** When updating in batches, sorting and merging costs can dictate the better approach.
9. **Forgetting auxiliary space.** `sorted(a)` creates a new list, whereas `a.sort()` mutates the existing list; internal sort algorithms may also use temporary memory.
10. **Ignoring comparison limitations.** Inconsistent key comparators or incomparable values undermine the correctness of sorting and binary search.

## 12. Self-Check

**Question 1.** Does the array `[9, 2, 5, 1]` have "order"?

**Answer:** It has **positional** order by index, yet is **not sorted** ascending by value. In this lesson it is an "unordered" array in the sense of *unsorted*.

**Question 2.** An ordered array holds one million numbers. Why is searching with binary search fast while inserting an arbitrary value can still be slow?

**Answer:** Binary search discards half the interval per step, taking O(log n); insertion must shift elements after the insertion point, taking O(n) in the worst case.

**Question 3.** In an unsorted array, how much does deleting by replacing the removed element with the last element cost once the index is known?

**Answer:** O(1) on a dynamic array supporting indexed access and O(1) end pop. However, the method changes positional order and excludes the cost of initially locating the index.

**Question 4.** When there are five occurrences of 7 in a sorted array, does a naive binary search guarantee returning the first 7?

**Answer:** No, unless a boundary-finding algorithm is specified. Use `bisect_left` to find the group's starting index, and `bisect_right` to find the position immediately after the group.

**Question 5.** Why do `sort` and `sorted` in Python differ for someone holding another reference to the list?

**Answer:** `list.sort()` mutates the list in place so all aliases referencing that list see the new order; `sorted(list)` returns a new list while leaving the original list unmodified.

**Question 6.** There are `n` records sorted by score. If a record's score is mutated directly through another reference, will binary search still always be correct?

**Answer:** No. Sorted order by score may be broken. Updates must go through an invariant-preserving API or rebuild the appropriate structure.

**Question 7.** With many range queries and very rare data updates, which array organization should you consider?

**Answer:** An ordered array, because it finds both bounds in O(log n) and reads `k` result elements in O(k); the initial sorting cost can be amortized across many fast queries.

**Question 8.** When adding a batch of `k` elements to a sorted array of length `n`, what approach avoids O(kn + k²) worst-case shifts?

**Answer:** Sort the new batch separately and merge the two sorted sequences; time is O(k log k + n + k), trading memory for the merged result if creating a new array.

## Takeaways

- **Ordered arrays** maintain a sorting rule by key; **unordered arrays** do not maintain that rule yet still have indices and may carry business ordering.
- On an ordered array, **binary search takes O(log n)** and range queries take O(log n + k), yet **arbitrary insertions/deletions are typically O(n)** due to element shifting.
- On an unordered array, **value search is O(n)** and end append is amortized O(1); **O(1) deletion by index** applies only when swapping with the last element is permitted.
- Data storage space is typically O(n) in both approaches; also consider dynamic array `capacity`, temporary buffers, and batch-processing costs.
- Choose a representation based on **operation specifications**, read/write ratio, duplicate-key handling, invariants to preserve, and time/space costs across the full data lifecycle.
