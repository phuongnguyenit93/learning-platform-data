# Linear and Binary Search from a Representation-Requirements Perspective

Suppose we store a list of product codes and need to answer: "Is code X in the list, and at what position?". We can check each element in turn, or repeatedly discard half of the remaining range. The second approach looks faster, yet is only correct when the data satisfies very specific conditions on **ordering** and **access capability**.

This lesson belongs to the **Arrays** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to use invariants, operations, and time/space analysis to choose appropriate structures. Here, the goal is not merely memorizing the complexities of two search algorithms, but understanding **why data representation determines those complexities**.

After this lesson, you will be able to:

- Describe the conditions for linear search and binary search to work correctly.
- Distinguish **random-access arrays** from linked lists that only support efficient sequential access.
- Write linear search, binary search, and variants finding the first or last position.
- Use **loop invariants** to prove binary search correctness and termination.
- Compare search, sort, insert, delete, and memory costs under realistic operation frequencies.
- Recognize situations where binary search finds quickly yet still **does not fit the whole system**.

## 1. What Do Arrays Provide to Search Algorithms?

An array represents a sequence of elements accessible by index. For a 0-indexed array, the `i`-th element is denoted `A[i]`, with `0 <= i < n` and `n` being the element count.

A key property of arrays in the RAM/word-RAM model is **O(1) random access by index**: to read `A[500]`, the algorithm does not need to step through `A[0], A[1], ..., A[499]`.

At the machine representation level, a fixed-size-element array typically allows computing addresses via:

```text
address(A[i]) = base_address + i * element_size
```

Assuming addresses and indices fit in one machine word and address calculation plus memory read cost constant time, we get `O(1)` for accessing `A[i]`. If elements are large objects or data lives on slow storage, real cost can differ; the model must then be re-evaluated.

**Dynamic arrays** retain `O(1)` indexed access, though they may reallocate when growing capacity. **Python `list`** is a dynamic array storing *object references*; thus the reference slots themselves are contiguous, while the referenced objects need not be contiguous. **C++ `std::vector<T>`** usually stores `T` objects directly in a contiguous region. Representation differences affect caching, memory footprint, and comparison costs, yet both support efficient indexed access.

### 1.1. Fast Access Does Not Mean Fast Search

An array gives `O(1)` to **read a known position**, yet when asked "where is the element with key `x`?", we do not yet know which index to read. We need a rule to pick the next position to probe:

- **No order information:** check elements one by one; in the worst case, read all `n` elements.
- **Sorted under an appropriate order:** read the middle element, compare with the target key, and discard half of the range.
- **Other index structures:** hash tables, search trees, or secondary indices can locate keys differently, at the cost of building and maintaining those structures.

Thus, binary search requires **two independent conditions**: the ability to locate a middle element quickly and the ability to deduce which half cannot contain the answer.

## 2. Linear Search: Minimal Assumptions About Representation

**Linear search** (or *sequential search*) checks elements one after another until it finds the target key or exhausts the data.

Example:

```text
Array:      [18, 7, 25, 9, 14]
Find x = 9:

index 0 -> 18 != 9
index 1 ->  7 != 9
index 2 -> 25 != 9
index 3 ->  9 == 9  => return 3
```

Linear search **does not require a sorted array**. It only requires being able to iterate through elements and check equality appropriately for the key.

### 2.1. Python Implementation

```python
def linear_search(values: list[int], target: int) -> int:
    """Return the first index with value equal to target; -1 if not found."""
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1


data = [18, 7, 25, 9, 14, 9]
assert linear_search(data, 9) == 3
assert linear_search(data, 100) == -1
assert linear_search([], 9) == -1
```

Specifying "return the first index" matters when duplicates exist. If only **existence** is needed, returning `True/False` suffices. If *all positions* are needed, continue scanning past the first match; outputting multiple positions also consumes proportional space.

### 2.2. Invariant and Correctness

Right before inspecting the element at index `i`, if the algorithm has not terminated, **every position `j < i` has been checked and none equaled `target`**.

- **Initialization:** at `i = 0`, no index is smaller than `0`, so the invariant holds.
- **Maintenance:** if `A[i] != target`, position `i` is ruled out and `i` increments; the invariant continues to hold.
- **Termination:** if equality is found, that is the first matching position; if `i = n`, all positions have been checked with no match.

That is why this method works even on unsorted data.

### 2.3. Cost

| Case | Key Comparisons | Time with `O(1)` Comparison |
| --- | --- | --- |
| Found at first position | `1` | `Θ(1)` |
| Found at position `i` | `i + 1` | `Θ(i+1)` |
| Not found | `n` | `Θ(n)` |
| Found at last position | `n` | `Θ(n)` |

Auxiliary space of the implementation above is `O(1)` beyond the input array. If comparing two keys takes `C` time—such as comparing long strings character by character—the upper bound on total search time is `O(nC)`.

Linear search also works naturally on **linked lists**, streams, and forward-only iterators: it only needs to advance to the next element without arbitrary-index access. For small sets or rare queries, it is often the simplest and most maintainable choice.

## 3. Binary Search: Data Order Is Part of the Contract

**Binary search** uses the property of a sorted sequence to eliminate half of the candidate positions in each step.

Suppose the array is sorted **non-decreasing**:

```text
Index:     0   1   2   3   4   5   6
Value:    [2,  4,  4,  4,  7,  9, 12]
```

If searching for `7` and probing middle position `mid = 3` yields value `4`, we know **every position from `0` through `3` cannot be `7`**. Hence we only need to continue in the right half. This elimination relies entirely on the sorted condition.

### 3.1. Required Conditions

1. **Appropriate order:** the sequence is sorted under the exact comparison rule the algorithm uses; if sorted descending, branch conditions must be adjusted accordingly.
2. **Efficient middle access:** arrays provide `A[mid]` in `O(1)`, keeping each step constant time.
3. **Well-defined index interval:** `0 <= mid < n`; left/right bounds update so the remaining interval shrinks on every iteration.
4. **Data is not mutated out of order during search:** if another thread mutates the array unsynchronized, assumptions can be violated.
5. **Consistent comparison relation:** keys have a suitable ordering; e.g., policies for `NaN` or `null` keys must be defined.

Violating the first condition can cause the algorithm to report "not found" for a value that is actually present. Violating the second keeps the **comparison count** small while making **element access time** large.

### 3.2. Designing with the Half-Open Interval `[left, right)`

An easy-to-prove version finds the **first position with value greater than or equal to `target`**, commonly called `lower_bound`. The returned position can be `n` if all elements are smaller than the target key.

Maintain candidate interval `[left, right)` and the invariant:

- Every position `i < left` has `A[i] < target`.
- Every position `i >= right` has `A[i] >= target` (if such positions exist).
- If a first position with `A[i] >= target` exists, it lies in `[left, right)` or equals the boundary when the interval becomes empty.

Initially `left = 0, right = n`. While the interval is non-empty:

```text
mid = left + (right - left) // 2

If A[mid] < target:
    left = mid + 1   # Discard mid and all positions before mid
Else:
    right = mid      # Keep mid as a candidate
```

Each iteration makes `right - left` strictly smaller. When `left == right`, that is the transition point from values `< target` to values `>= target`.

### 3.3. Python Implementation: `lower_bound` and Exact Search

```python
def lower_bound(values: list[int], target: int) -> int:
    """Smallest index i where values[i] >= target, or len(values)."""
    left, right = 0, len(values)

    while left < right:
        mid = left + (right - left) // 2
        if values[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


def binary_search_first(values: list[int], target: int) -> int:
    """Find first occurrence; -1 if absent."""
    i = lower_bound(values, target)
    if i < len(values) and values[i] == target:
        return i
    return -1


data = [2, 4, 4, 4, 7, 9, 12]
assert lower_bound(data, 4) == 1
assert binary_search_first(data, 4) == 1
assert lower_bound(data, 5) == 4   # Insertion index preserving order
assert binary_search_first(data, 5) == -1
assert lower_bound(data, 20) == len(data)
assert binary_search_first([], 4) == -1
```

The expression `left + (right - left) // 2` avoids adding two large indices directly, which can cause **integer overflow** in languages with fixed-width integers. Python has arbitrary-precision integers so it avoids that overflow, yet writing it this way preserves consistency when porting across languages.

### 3.4. Step-by-Step Trace

With `A = [2,4,4,4,7,9,12]` and `target = 4`:

| Step | `left` | `right` | `mid` | `A[mid]` | Update |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 7 | 3 | 4 | `right = 3` |
| 2 | 0 | 3 | 1 | 4 | `right = 1` |
| 3 | 0 | 1 | 0 | 2 | `left = 1` |
| End | 1 | 1 | — | — | First index `A[i] >= 4` is `1` |

The algorithm does not stop immediately upon seeing `4` at index `3`, because the specification asks for the **first occurrence**. To return any index matching the target, another binary search variant can stop on match; however, that variant does not automatically return the first index when duplicates exist.

### 3.5. Why Is the Algorithm Correct and Terminating?

**Initialization:** before starting, there are no positions `i < 0` and no positions `i >= n`; the invariant holds.

**Maintenance:**

- If `A[mid] < target`, since the array is sorted, every `A[i]` with `i <= mid` is also `< target`. Setting `left = mid + 1` skips no valid position.
- If `A[mid] >= target`, every `A[i]` with `i >= mid` is `>= target`. Setting `right = mid` retains `mid`, which may be the first position.

**Termination:** in every iteration with `left < right`, `mid` satisfies `left <= mid < right`; the update always shrinks the interval by at least one element. Since interval length is a non-negative integer, the loop terminates with `left == right`. The invariant then guarantees every element before `left` is `< target` and every element from `left` onward is `>= target`. An equality check at that index distinguishes **present** from **absent**.

## 4. Cost Analysis: Why Is Binary Search `O(log n)`?

Let `m` be the number of positions remaining to inspect. Each iteration picks the middle element and reduces the remaining interval to at most roughly half:

```text
Initially:     n positions
After 1 step:  at most about n/2 positions
After 2 steps: at most about n/4 positions
...
After k steps: at most about n/2^k positions
```

When very few elements remain, the loop terminates. Worst-case iterations are proportional to `log₂(n+1)`, so:

- **Worst-case time:** `O(log(n+1))`, commonly written `O(log n)` for `n >= 2`.
- **Auxiliary space (iterative):** `O(1)`, needing only a few index variables.
- **If key comparison costs `C`:** time can rise to `O(C log(n+1))` under the `O(1)` indexed-access model.
- **If implemented recursively:** uses `O(log n)` call-stack space; the iterative version avoids this stack memory.

Linear search takes `O(n)` worst-case time and can stop right at the start. Early-exit binary search ("return on match") can also stop at the middle on step one; by contrast, `lower_bound` above continues to pinpoint the **first boundary**, so it typically runs a logarithmic number of iterations even after encountering a matching value.

| Criterion | Linear Search | Binary Search on Sorted Array |
| --- | --- | --- |
| Needs prior sorting? | No | Yes, under the exact comparison rule |
| Needs fast middle access? | No | Yes, to achieve logarithmic time |
| Worst-case steps | `Θ(n)` | `Θ(log(n+1))` for boundary search |
| Time with `O(1)` comparison | `O(n)` | `O(log(n+1))` |
| Iterative auxiliary space | `O(1)` | `O(1)` |
| Easy on linked list / stream? | Yes | Inefficient if only sequential access exists |
| With duplicates | Easy to return first along scan direction | Must choose whether to return any, first, or last |

The `O` bounds in the table cover **searching existing data**. They exclude initial sorting costs or order maintenance under updates.

## 5. Representation Requirements Often Overlooked

### 5.1. Linked Lists: Finding the "Middle" Is Not Free

A singly linked list looks like:

```text
head -> [2] -> [4] -> [7] -> [9] -> [12] -> null
```

Nodes are not directly accessible by index like an array. Reading the `i`-th node from `head` can take `Θ(i)` pointer hops. Thus, even if the data **is sorted**, a "pick middle node each step" binary search does not run in `O(log n)` time on an ordinary linked list.

In a naive implementation that always counts from the head to find each interval's midpoint, worst-case pointer traversals can total `Θ(n)` for a single search. In C++, `std::lower_bound` on a forward iterator can perform `O(log n)` **comparisons** while performing `O(n)` **iterator increments**. "Few comparisons" does not imply "low data-access time".

If a problem needs frequent ordered searches without needing a contiguous array, a **balanced search tree** supports `O(log n)` searches across nodes. Thus, performance requirements directly shape the choice of **representation structure**.

### 5.2. Sorted Arrays: Fast Reads, Potentially Expensive Updates

To keep an array sorted ascending:

1. Use `lower_bound` to find the insertion index in `O(log n)` comparisons.
2. Shift subsequent elements right to make room, typically taking `O(n)` worst-case time.
3. Write the new element and increment size.

Total worst-case cost of inserting into the middle of a dynamic array remains **`O(n)`**, regardless of how fast binary search locates the spot. Deleting an element also typically shifts elements left in `O(n)` worst-case time. Dynamic arrays may reallocate when exceeding capacity; appending at the end is **amortized** `O(1)`, yet appending does **not preserve sorted order** if the new value is less than the last element.

For example, inserting `5` into `[2, 4, 7, 9]` finds index `2` and shifts `7, 9` right to produce `[2, 4, 5, 7, 9]`. The shifted elements are part of the cost.

### 5.3. Keys and Indices After Sorting

Suppose the original records are:

```text
Original index:  0          1          2
                (42, "A")  (15, "B")  (30, "C")
```

After sorting ascending by code:

```text
New index:       0          1          2
                (15, "B")  (30, "C")  (42, "A")
```

Binary search returns the **position in the sorted array**, not the original position. If the problem needs a stable reference back to the original record, store `original_index` or an immutable identifier and look it up through that identifier.

```python
records = [(42, "A"), (15, "B"), (30, "C")]
indexed = [
    (key, original_index, payload)
    for original_index, (key, payload) in enumerate(records)
]
indexed.sort(key=lambda item: item[0])

# indexed = [(15, 1, "B"), (30, 2, "C"), (42, 0, "A")]
# Searching code 30 in indexed gives original_index = 2.
```

**Watch out for copies and identities:** for large record arrays, building a sorted copy with original indices consumes extra memory. If objects are shared by reference, sorting or copying a list of references does not deep-copy the objects' contents.

### 5.4. Duplicates and Mismatched Comparison Keys

Binary search can return wrong or ambiguous results if the ordering rule differs from the query rule. Cases requiring clear specification include:

- Array sorted **descending** while code assumes ascending.
- Sorted by `name` yet searched by `id`; ordering by `name` does not allow discarding half the range based on `id`.
- Duplicate keys exist; specify whether to return **any**, **first**, **last**, or **all**.
- Comparator differences regarding case sensitivity, locale, `null`, or special floating-point values.
- A record's key is mutated after sorting without re-sorting.

For example, `[3, 8, 2, 10]` is unsorted. Binary searching for `2` can inspect middle element `8`, discard the right half, and miss `2`. That is not an optimization bug, but a **violation of the algorithm's precondition**.

## 6. Common Binary Search Variants on Arrays

### 6.1. `lower_bound` and `upper_bound`

When an array is sorted non-decreasing:

- `lower_bound(x)`: first index `i` such that `A[i] >= x`.
- `upper_bound(x)`: first index `i` such that `A[i] > x`.
- Indices equal to `x`, if any, lie in the half-open interval `[lower_bound(x), upper_bound(x))`.
- The count of elements equal to `x` is `upper_bound(x) - lower_bound(x)`.

```python
def upper_bound(values: list[int], target: int) -> int:
    """Smallest index i where values[i] > target, or len(values)."""
    left, right = 0, len(values)

    while left < right:
        mid = left + (right - left) // 2
        if values[mid] <= target:
            left = mid + 1
        else:
            right = mid

    return left


data = [2, 4, 4, 4, 7, 9, 12]
first = lower_bound(data, 4)  # 1, using definition from Section 3
after_last = upper_bound(data, 4)  # 4
assert after_last - first == 3
assert data[first:after_last] == [4, 4, 4]
```

Both boundary searches take `O(log(n+1))` time counting only the search itself. **Creating a slice** `data[first:after_last]` costs extra time and memory proportional to the copied elements; merely returning the two indices does not.

In Python, standard library `bisect` provides `bisect_left` and `bisect_right` with corresponding insertion-point semantics. Example:

```python
from bisect import bisect_left, bisect_right

data = [2, 4, 4, 4, 7, 9, 12]
assert bisect_left(data, 4) == 1
assert bisect_right(data, 4) == 4
```

These functions **assume data is already sorted** under the comparison used; they do not check or restore the sorting invariant.

### 6.2. Insertion Positions and Searching on a Monotonic Condition

If key `x` is absent, `lower_bound(x)` is still useful: it is the spot where `x` can be inserted to maintain ascending order. A broader application of binary search is locating the **boundary of a monotonic predicate**:

```text
Index:    0  1  2  3  4  5  6
P(i):     F  F  F  T  T  T  T
                   ^
         find first True position
```

If `P(i)` can be evaluated in `O(1)` and a threshold exists where prior values are `False` and subsequent values are `True`, we can find the threshold by halving the range. What matters is **monotonicity of the predicate result**, not necessarily "a sorted array of numbers" in the narrow sense.

However, if a single evaluation of `P(mid)` costs `O(f(n))`, total cost can be `O(f(n) log n)`. Do not infer logarithmic runtime solely from the loop iteration count.

## 7. Workload Tradeoffs: How Many Searches vs. How Many Edits?

Algorithm choice should consider the **full data lifecycle**. Let `n` be element count, `q` be lookup count, and `u` be insertion/deletion count during usage. The table below assumes constant-time key comparisons, no concurrent updates, and ignores implementation constant factors.

| Approach | Data Preparation | Each Search | Typical Insert/Delete | When Worth Considering? |
| --- | --- | --- | --- | --- |
| Unsorted array + linear search | `O(1)` if data already exists | `O(n)` worst | End append `O(1)` amortized; positional delete can be `O(n)` if order kept | Small data, few queries, avoid indexing overhead |
| Sorted array + binary search | Sort typically `O(n log n)` | `O(log n)` | Insert/delete `O(n)` worst due to shifting | Many queries, relatively static data, ordered/range queries needed |
| Hash table | Build typically `O(n)` expected under hash/load assumptions | `O(1)` expected | `O(1)` expected; occasional expensive rehash | Frequent exact lookups; key ordering unnecessary |
| Balanced search tree | Build from sequential inserts `O(n log n)` worst | `O(log n)` worst | `O(log n)` worst | Frequent updates plus frequent ordered/range queries |

If data **never changes**, the cost of `q` linear searches has an `O(qn)` upper bound; sorting once then binary searching is typically estimated at `O(n log n + q log n)`. When `q` is large enough, the initial sort cost is amortized. Yet **Big-O gives no exact break-even threshold**: measure with realistic sizes, key distributions, and hardware.

With continuous updates, a sorted array can pay `O(un)` worst-case maintenance to stay ordered. In that case, a tree-based ordered structure or separate index may fit better. Hash tables give fast exact lookups yet do not natively support ordered range queries `[a,b]`.

### 7.1. Design Example: Product Code Lookup

A system has 200,000 product codes, handling millions of exact lookups daily while the catalog updates infrequently. An **array of records sorted by code** can fit well if index-structure overhead must be kept low and updates can be batched; lookups use binary search, while updates are queued and re-sorted on schedule.

If the system needs continuous key updates without ordered traversal, a **hash table** may fit better. If it must frequently query all codes in a range, a **balanced tree** or sorted array regains the ordering advantage. The decision hinges on search time, order-maintenance cost, memory footprint, and consistency requirements.

### 7.2. Large Data and Memory Access Patterns

Under word-RAM, reading `A[mid]` is `O(1)`. On real hardware, binary search jumps between distant positions, potentially triggering cache misses or memory-page accesses. Linear search over a contiguous array reads sequentially, typically leveraging caches and hardware prefetching well. Consequently, on **very small arrays**, linear search can beat binary search in wall-clock time despite a worse asymptotic bound.

If data resides on disk or in paged storage, I/O cost must be analyzed separately. Structures like **B-trees/B+ trees** are designed to minimize page accesses for large datasets; counting RAM comparisons alone does not capture total cost.

## 8. Common Bugs and Testing

| Bug | Consequence | Prevention |
| --- | --- | --- |
| Running binary search on unsorted array | False "not found" or wrong index | Verify sorted precondition under the exact key |
| Using `low <= high` with wrong bound updates | Infinite loop or missing last element | Stick consistently to closed or half-open intervals; prove bounds shrink |
| Setting `right = mid - 1` in `lower_bound` | Can skip the first index satisfying `A[i] >= x` | Use `[left,right)` and `right = mid` when condition holds |
| Skipping equality check after `lower_bound` | Confuses insertion point with found index | Check `i < n` and `A[i] == target` |
| Ignoring duplicate elements | "First/last" result is not guaranteed | Use `lower_bound`/`upper_bound` as required |
| Searching by a different key than sorted by | Binary search discards the wrong half | Sort and search using the same ordering relation |
| Mutating array unsynchronized during search | Sorting invariant or index bounds can break | Use snapshots, locks, or appropriate versioning |
| Assuming a "sorted" linked list searches in `O(log n)` | Ignores traversal time to middle nodes | Distinguish comparison count from random-access cost |
| Counting only `O(log n)` and ignoring preprocessing | Underestimates total cost | Account for build/sort, search, insert/delete, and space |

### 8.1. Minimal Test Suite

A search implementation should cover at least these cases:

```python
# Using linear_search, lower_bound, binary_search_first from above.
assert linear_search([], 1) == -1
assert linear_search([5], 5) == 0
assert linear_search([5], 7) == -1

assert binary_search_first([], 5) == -1
assert binary_search_first([5], 5) == 0
assert binary_search_first([5], 7) == -1
assert binary_search_first([1, 3, 5, 7], 1) == 0
assert binary_search_first([1, 3, 5, 7], 7) == 3
assert binary_search_first([1, 3, 5, 7], 4) == -1
assert binary_search_first([2, 2, 2, 2], 2) == 0
assert lower_bound([2, 2, 2, 2], 3) == 4
assert lower_bound([2, 2, 2, 2], 1) == 0
```

These tests exercise empty arrays, single-element arrays, start/end boundaries, absent keys, and duplicate keys. For binary search, testing only random arrays can miss *off-by-one* bugs at the boundaries.

## 9. Practice Exercises

**Exercise 1 — Choosing a Search Method.** A program receives events in arrival order, has no index, and only occasionally needs to check a code. Can linear or binary search be applied immediately? To use binary search, what representation change is needed?

**Exercise 2 — Execution Trace.** Given `[1, 3, 3, 3, 8, 11]`, write down the `(left,right)` pairs after each iteration of `lower_bound(A, 3)` and the final returned index.

**Exercise 3 — Duplicates.** On the same array above, compute `lower_bound(3)`, `upper_bound(3)`, and the count of elements equal to `3`.

**Exercise 4 — Sorted Linked List.** Why can we not claim binary search runs in `O(log n)` time on a singly linked list with only `next` pointers? If we still run `lower_bound` on a forward-only iterator, distinguish comparison count from iterator-step count.

**Exercise 5 — Insertion Cost.** A sorted dynamic array has one million elements. Why does using binary search to find the insertion spot not make the entire insertion `O(log n)`? Give a case where many elements must shift.

**Exercise 6 — Preserving Original Indices.** You want to binary-search by score yet still report each record's position before sorting. Propose a data representation and identify the extra memory cost.

**Exercise 7 — Range Query.** Describe how to return the count of elements in an ascending array with values in the closed interval `[a,b]` using two binary boundary searches, assuming `a <= b`.

<details>
<summary>Answer Hints</summary>

1. Linear search applies immediately since it only iterates and compares. Binary search requires data sorted by the query key and efficient middle-element access (such as a sorted array or an appropriate index structure).
2. Initially `(0,6)`; `mid=3` has value `3` so `(0,3)`; `mid=1` has value `3` so `(0,1)`; `mid=0` has value `1` so `(1,1)`. Returns `1`.
3. `lower_bound(3)=1`, `upper_bound(3)=4`, occurrence count is `4-1=3`.
4. Finding the middle node requires following links, lacking `O(1)` random access. It may take only `O(log n)` comparisons yet still incur up to `O(n)` iterator advances to locate midpoints in a standard implementation.
5. Inserting near the front can require shifting nearly a million elements right, taking `Θ(n)` time; if capacity is exceeded, it can also trigger reallocation.
6. Sort records as `(key, original_index, payload)` or sort an index array referencing original records; read `original_index` after searching. Requires extra memory for indices and possibly an auxiliary sorted array.
7. Compute `L=lower_bound(a)` and `R=upper_bound(b)`; count is `R-L`. Two searches on an `O(1)`-indexed array give total `O(log(n+1))`, without copying elements in the range.

</details>

## 10. Takeaways

**Linear search requires only traversal; binary search requires both sorted order and efficient middle-element access.** Arrays let you read `A[i]` in `O(1)`, giving binary search `O(log n)` comparison steps for primitive keys, whereas linked lists only support sequential stepping and cannot achieve the same runtime from sortedness alone.

When choosing a representation, examine **how often data mutates, whether original positions are needed, whether keys duplicate, lookup volume, per-comparison cost, and the price of maintaining order**. A good algorithm satisfies the data contract and optimizes the **overall workload**, not just the search step on paper.
