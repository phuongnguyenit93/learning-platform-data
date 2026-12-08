# Indexed Access and the Limits of Value-Based Search

Arrays let you read an element at a **known position** very quickly. Yet when you only know the **value to find** without knowing where it sits, the program usually has to inspect elements one by one. The two requests "get the element at index 4" and "find the element with value 4" sound similar in phrasing, but they are two distinct problems in terms of input information, algorithms, and complexity.

This lesson belongs to the **Arrays** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data-structure foundations through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**; while studying invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on the array's strength in indexed access, the limits of searching by value, and the conditions under which other search methods become efficient.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **index**, **value**, **identifier key**, and **memory address**; never equate "value x" with "position x".
2. Explain why reading `a[i]` at a valid index costs **O(1)** in the random-access array model.
3. Write linear search; analyze best case, worst case, and auxiliary space.
4. Recognize duplicate values, absent values, and boundary conditions that change search results.
5. State the exact preconditions for using binary search and why sorting also has a cost.
6. Choose between linear scanning, sorted arrays, and key-based indexing as search or update frequency changes.

## 2. Indexed Access: The Target Position Is Already Known

### 2.1. An Index Is a Position in the Array

An array of n elements has positions typically numbered from **0** to **n − 1**. In Python and many popular languages, the expression `a[i]` requests the element at index `i`:

~~~python
values = [12, 35, 18, 35, 42]

assert values[0] == 12  # First element
assert values[3] == 35  # Fourth element
assert len(values) == 5
~~~

Diagram:

~~~text
Index:     0    1    2    3    4
         +----+----+----+----+----+
Value:   | 12 | 35 | 18 | 35 | 42 |
         +----+----+----+----+----+
                         ^
                         |
                       a[3] = 35
~~~

An **index** is a position; a **value** is the content at that position. The fact that `a[3] == 35` says nothing about `a[35]`, nor does it mean 35 appears only once. In the sample array, the value 35 also sits at index 1.

Suppose an application holds a list of scores. The question "What is the fourth element's score?" already provides the position and only needs `a[3]`. The question "Does the score 35 exist?" does not provide a position; the program must search for which positions hold that value.

### 2.2. Why Is `a[i]` Typically O(1)?

For an **array of fixed-size elements stored contiguously in memory**, the address of the i-th element can be computed by:

\[
\text{address}(a[i]) = \text{base} + i \times \text{sizeOfElement}
\]

where `base` is the address of the first element and `sizeOfElement` is the size of each element in bytes. The program does not need to step through `a[0]`, `a[1]`, ... before reaching `a[i]`.

C example:

~~~c
#include <assert.h>
#include <stddef.h>

int main(void) {
    int a[] = {12, 35, 18, 35, 42};
    size_t n = sizeof(a) / sizeof(a[0]);
    size_t i = 3;

    if (i < n) {
        assert(a[i] == 35);
        assert(&a[i] == a + i);
    }
    return 0;
}
~~~

This is **random access** in the sense that you can retrieve the element at any index without sequentially traversing prior elements. The word "random" here does **not** mean the element or index is picked by a random-number generator.

In standard analysis, computing the address and reading/writing a fixed-size element takes a number of steps that does not grow with n, so it is regarded as **O(1)**.

> **Important condition:** O(1) is the cost of the access operation when the index is known and valid. It does not include *finding the index* from a value whose position is unknown, loading data from disk, network latency, or an arbitrary operation inside an object.

### 2.3. Dynamic Arrays and Reference Arrays

Python's `list` type is a **dynamic array of object references**. The slots holding references are organized for O(1) positional access, even though the objects themselves—such as strings or sublists—may live in separate memory regions.

~~~python
items = ["mảng", "stack", "đồ thị"]

assert items[1] == "stack"
items.append("cây")  # Appending at the end is typically amortized O(1)
assert items[3] == "cây"
~~~

Dynamic arrays also maintain spare capacity and occasionally must reallocate when growing. Thus, **amortized O(1) end-append** does not mean every single append takes O(1) time. Even so, reading `items[i]` at a valid index remains O(1) under Python list's complexity model.

### 2.4. Valid Indices and Negative Indices

For a 0-indexed array of n elements, a valid non-negative index must satisfy:

\[
0 \le i < n
\]

With n = 5, `a[5]` is **not** a readable sixth element. Python raises `IndexError` when an index is out of range; in C, reading `a[5]` on a five-element array is an out-of-bounds access and can cause **undefined behavior**.

~~~python
values = [12, 35, 18, 35, 42]
i = 5

if 0 <= i < len(values):
    print(values[i])
else:
    print("Chỉ số nằm ngoài mảng")
~~~

**In Python specifically**, negative indices allow counting from the end: `values[-1]` returns 42, `values[-2]` returns 35. This is Python's convention; do not apply it to C arrays. In C, `a[-1]` does not mean the last element of the array, and for `a` above that access is invalid.

A helpful invariant when traversing arrays in 0-indexed languages: **before each read of `a[i]`, i must lie within the allowed element index range**.

## 3. Searching by Value: The Target Position Is Unknown

### 3.1. "Finding Value x" Can Mean Multiple Things

Given the array:

~~~text
Index:       0   1   2   3   4   5
Value:       8   3   8   5   1   8
~~~

Different questions:

| Question | Example Result | Operation Needed |
| --- | --- | --- |
| What is `a[2]`? | `8` | Fetch by known index |
| Does value `8` exist? | `True` | Check existence |
| What is the first index with `8`? | `0` | Find first occurrence |
| Which indices contain `8`? | `[0, 2, 5]` | Find all occurrences |
| How many elements equal `8`? | `3` | Count occurrences |
| What is the last position with `8`? | `5` | Find last occurrence |

On the same array, the **result type** and **when the algorithm may stop** differ. If you only need *yes or no*, you can stop as soon as one match is found. If you need *all positions*, you generally must inspect the entire array.

### 3.2. Values Do Not Determine Indices

For example:

~~~python
a = [8, 3, 8, 5, 1, 8]

assert a[3] == 5
assert a.index(8) == 0
assert a.index(3) == 1
~~~

There is no general formula like "index equals value" or "index equals value divided by a constant" for an arbitrary array. An array can contain **duplicate values**, **negative values**, strings, complex objects, and arbitrary gaps in the value domain.

Even when values are integers, reading `a[x]` asks about **position x**; it does not mean "find the element with value x". Exceptions arise only when the problem imposes an extra special invariant, such as an array constructed so that `a[i] == i`; such an invariant cannot be inferred from the definition of an array.

## 4. Linear Search on an Unsorted Array

### 4.1. Algorithm for Finding the First Occurrence

**Linear search** inspects elements sequentially from left to right until it encounters the target value or reaches the end of the array.

~~~python
def find_first(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1

scores = [7, 9, 6, 9, 8]

assert find_first(scores, 9) == 1
assert find_first(scores, 8) == 4
assert find_first(scores, 10) == -1
assert find_first([], 9) == -1
~~~

The function returns `-1` when not found, because `-1` lies outside the **non-negative index** domain 0..n−1 that the function specifies as its return convention. When using Python, watch out: `values[-1]` accesses the last element, so **do not use `values[find_first(...)]` directly before checking the return value**.

Trace when searching for value 6:

~~~text
Array:       [7, 9, 6, 9, 8]
Index:        0  1  2  3  4
Compare:     7? 9? 6?
              x  x  ✓
Result: index 2, after 3 comparisons.
~~~

If the target value is absent, such as 10, the algorithm must check all five positions before concluding it is not found.

### 4.2. Time Complexity

Let n be the number of elements in the array.

- **Best case: O(1)** — the first element matches, requiring only one comparison.
- **Worst case: O(n)** — the element is at the end or completely absent, requiring checking all n elements.
- **Average case: O(n)** under the standard assumption that the target position is roughly uniformly distributed across the n positions. If the target appears once at a uniformly random position, the average number of comparisons is \((n+1)/2\).
- **Auxiliary space: O(1)** — only an index and a few temporary variables, beyond the input array.

These conclusions treat **the cost of comparing an element with target as O(1)**. For comparing long strings or objects with complex `==` operators, the cost per comparison also depends on the value's size and rules.

### 4.3. When All Positions or Occurrence Counts Are Needed

A first occurrence does not imply a unique occurrence:

~~~python
def find_all(values, target):
    return [
        i
        for i, value in enumerate(values)
        if value == target
    ]

values = [8, 3, 8, 5, 1, 8]

assert find_all(values, 8) == [0, 2, 5]
assert find_all(values, 9) == []
assert sum(value == 8 for value in values) == 3
~~~

The function `find_all` **always scans the entire array in O(n)**, and returns k positions so it requires **O(k)** space for the output. In the case where every element matches, k = n and output space is O(n). If only a count is needed, you can scan with a counter in O(1) auxiliary space.

### 4.4. Loop Invariant of Linear Search

At the start of the loop iteration at index i in `find_first`, every position from 0 through i−1 has been checked and none equaled the target. This is the **loop invariant**.

- **Initialization:** before the first iteration, i = 0; there are no elements to prove yet.
- **Maintenance:** if `a[i]` does not equal target, the checked prefix grows to include element i while still not containing target.
- **Termination:** if target is encountered, i is the **first matching index**; if the array ends, no index matches.

The invariant explains **correctness**, whereas Big-O explains **cost**. A fast algorithm that returns the wrong position when duplicates exist still fails the specification.

## 5. Fundamental Limits When an Array Is Unsorted and Unindexed

Suppose an unsorted array holds n values, and an algorithm can inspect only one position's value at a time. Without looking at the last position, can it guarantee with certainty that **target is absent**?

No. The uninspected position might hold target. Two arrays can be identical at every position the algorithm inspected yet differ at that single uninspected position—one containing target, the other not. Therefore, to answer accurately in the worst case, any existence-checking algorithm using value comparisons must inspect **Ω(n)** elements on data without additional supporting structure.

That is why linear search has O(n) worst-case time and, in order of growth, is **optimal in this model**. The fact that an array supports O(1) arbitrary-index reads does **not** make searching for an element of *unknown position* O(1).

The assumptions behind this conclusion must be stated explicitly:

- **No known order:** if the array is sorted by an appropriate criterion, many positions can be eliminated after each comparison.
- **No secondary index:** if a map from value/key to positions has already been built, lookups can avoid scanning the entire array each time.
- **No special information about the data:** a small value domain, positions derivable by formula, or reliable distribution properties can enable specialized approaches.
- **No preprocessing:** sorting or indexing must still pay construction, memory, and update-maintenance costs.

Another useful lower bound is **output cost**: if k positions match and all k positions must be returned, merely producing the k results requires at least **Ω(k)** time, even if search is index-assisted.

## 6. When the Array Is Sorted: Binary Search

### 6.1. Preconditions

**Binary search** exploits order to repeatedly eliminate roughly half of the remaining positions. On an ascending array, comparing target with the middle element determines whether to continue in the left half or right half.

~~~text
Ascending array: [2, 4, 7, 9, 13, 18, 22, 27, 31]
Index:            0  1  2  3   4   5   6   7   8

Find 22:
- Middle index 4: 13 < 22  -> discard 0..4
- Middle index 6: 22 == 22 -> found at 6
~~~

The condition is not merely "the array looks increasing". **The entire segment being searched must be strictly ordered under the exact same comparison relation used by the algorithm**. If the data is unsorted or an update breaks the order, results can be wrong even though the code runs without error.

### 6.2. Implementation Returning the First Index

The implementation below uses the half-open search range `[left, right)` and finds the **first position with value at least target** (lower bound). This handles duplicates cleanly.

~~~python
def lower_bound(values, target):
    """Precondition: values is sorted in ascending order."""
    left, right = 0, len(values)

    while left < right:
        mid = left + (right - left) // 2

        if values[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


def find_first_sorted(values, target):
    i = lower_bound(values, target)
    if i < len(values) and values[i] == target:
        return i
    return -1


a = [2, 4, 4, 4, 7, 9, 9, 13]

assert lower_bound(a, 4) == 1
assert find_first_sorted(a, 4) == 1
assert find_first_sorted(a, 9) == 5
assert find_first_sorted(a, 10) == -1
assert lower_bound(a, 10) == 7
~~~

In each step, the uneliminated interval shrinks by roughly half, so search time is **O(log n)**; the algorithm uses only a few index variables, so auxiliary space is **O(1)**. For n = 1,000,000, the number of interval halvings is on the order of 20 rather than potentially comparing a million elements in a linear scan. This compares operation counts under the model, not a guarantee of wall-clock runtime.

**Core invariant of `lower_bound`:** every position before `left` has a value strictly less than target; every position from `right` onward has a value greater than or equal to target. When `left == right`, that is the first insertion position preserving ascending order. This position **may equal n**, i.e., immediately past the end of the array; check bounds before accessing.

### 6.3. Using Python's `bisect` Module

Python provides the standard library module `bisect` for sorted arrays:

~~~python
from bisect import bisect_left, bisect_right

a = [2, 4, 4, 4, 7, 9, 9, 13]

left = bisect_left(a, 4)
right = bisect_right(a, 4)

assert (left, right) == (1, 4)
assert a[left:right] == [4, 4, 4]

i = bisect_left(a, 5)
assert i == 4
assert i < len(a) and a[i] != 5
~~~

These two functions identify the half-open interval `[left, right)` containing elements equal to target in an appropriately sorted array. Finding the two boundaries takes **O(log n)** comparisons; if you need to **return k elements** or create a slice `a[left:right]`, outputting/copying those k elements adds **O(k)** time and space.

The `bisect` functions do not check whether the array is sorted. `bisect_left` can also return a valid insertion position even when target is absent—so check `i < len(a) and a[i] == target` before concluding it was found.

### 6.4. Cost of Creating and Maintaining Order

If an array is unsorted and you only need to look up a single value, sorting beforehand is usually not worthwhile:

- **Sorting with standard comparison algorithms:** O(n log n).
- **One binary search after sorting:** O(log n).
- **Linear search directly on the unsorted array:** O(n).

Thus, `sort + binary search` typically takes **O(n log n)** total time for a single query, asymptotically worse than one O(n) scan. Sorting becomes worthwhile when **there are many repeated queries** and the sorted state can be reused.

Even on a sorted array, **inserting or deleting at an arbitrary position** can still take O(n) due to shifting elements; finding the insertion position in O(log n) does not eliminate shifting cost. Another structure like a **balanced search tree** can support key lookups and updates in O(log n) worst-case time, though it lacks the same direct access to the i-th element as an array unless augmented with rank/order-statistic information.

## 7. Using Value or Key Indexing for Fast Lookups

### 7.1. A Map Can Lead from Values to Positions

If a dataset changes infrequently yet repeatedly asks "where is value x located?", we can build a **secondary index**:

~~~python
def build_positions_index(values):
    positions = {}

    for i, value in enumerate(values):
        positions.setdefault(value, []).append(i)

    return positions


a = ["cây", "mảng", "heap", "mảng", "queue"]
positions = build_positions_index(a)

assert positions["mảng"] == [1, 3]
assert positions.get("stack", []) == []
assert positions["heap"] == [2]
~~~

The index uses a Python dictionary to map each **hashable value** to a list of positions where it appears. For n elements:

- Building the index: **expected O(n)** for n hash/map operations and list appends, assuming O(1) average hashing/key comparison.
- Auxiliary space: **O(n)** to store positions and map structure.
- Looking up the position list for a value: **expected O(1)** to fetch a reference to the list; reading or outputting k positions takes an extra **O(k)** time.
- Hash table worst case can be higher due to collisions, rehashing, or expensive hashing/comparisons.

The index above **does not apply directly to unhashable values** such as `list` when used as Python dictionary keys. You must choose a normalized/hashable key representation, or use a different search method.

### 7.2. Array Updates Can Make the Index Stale

A positional index must always stay consistent with the array. For example:

~~~python
a = ["cây", "mảng", "heap", "mảng"]
positions = build_positions_index(a)
assert positions["heap"] == [2]

a.insert(0, "stack")

# Do not use the old positions index to draw conclusions.
assert a[2] == "mảng"
assert a[3] == "heap"

positions = build_positions_index(a)
assert positions["heap"] == [3]
~~~

Inserting at the front **shifts every old index right by one**, making the `value -> [indices]` map stale. Deletions, re-sorting, or value replacements must likewise have clear synchronization rules.

If a system needs lookups by a **persistent ID**, it is often cleaner to keep an `id -> record` map alongside an array holding the ordering of IDs. Then the ID stays attached to the record while the array index reflects the current list position. However, removing an ID from the ordering array is still typically O(n); no structure gives everything for free.

### 7.3. When Should You Use an Index?

Consider three factors:

1. **Number of queries:** if you only look up once or twice, an O(n) linear scan is simple and usually sufficient.
2. **Data updates:** if you constantly insert at the front, delete in the middle, or reorder, a positional index becomes expensive to maintain.
3. **Memory:** storing an extra map and position lists requires O(n) auxiliary space, not counting hash table metadata.

For a static array queried repeatedly, index construction cost can pay off. For a dataset changing continuously, measure the cost of rebuilding or updating the index, not just lookup time.

## 8. Operation and Cost Comparison Table

| Operation on n Elements | Precondition | Time | Auxiliary Space | Notes |
| --- | --- | --- | --- | --- |
| Read `a[i]` | Valid index, structure supports random access | **O(1)** | **O(1)** | Position already known |
| Write `a[i] = x` | Valid index | **O(1)** | **O(1)** | Excludes large-object copy costs depending on language |
| Find first via linear scan | No sorting required | **O(1)** best; **O(n)** worst | **O(1)** | Stops at first match |
| Verify absence via scan | No index/other info | **O(n)** | **O(1)** | Usually must inspect every element |
| Find all k positions via scan | No sorting required | **O(n)** | **O(k)** for output | k can be 0 or n |
| Find via binary search | Array sorted in right order | **O(log n)** | **O(1)** when iterative | With duplicates, pick boundary rule |
| Output k values via two binary bounds | Array sorted | **O(log n + k)** | **O(k)** if copying result | Bounds found via binary search, then output |
| Sort then search once | Unsorted array | **O(n log n)** typical | Depends on sort algorithm/library | Cannot count only O(log n) |
| Build value → positions map | Appropriately hashable keys | **O(n)** expected | **O(n)** | Preprocessing cost |
| Lookup in built map | Index still in sync | **O(1)** expected for entry access | **O(1)** for lookup | Returning k positions adds O(k) output cost |
| Insert/delete at front or middle of dynamic array | No sorting required | **O(n)** worst case | Usually **O(1)** aux besides reallocation | Must shift elements, altering indices |

**Note on reading the table:** times are measured in the standard model where indexing, hashing, and value comparison have reasonable unit cost. When each value is a very long string or complexly compared object, comparison cost must be added. Big-O notations distinguish **best case**, **worst case**, **expected**, and **amortized** bounds; do not conflate them.

## 9. Practical Limits When Comparing Values

### 9.1. Duplicate Values

An array may contain multiple equal values. If the problem asks for the **first position**, scan left-to-right or use `bisect_left` on a sorted array. If it asks for the **last position**, find the right boundary or scan right-to-left. If **all** are needed, do not stop at the first match.

Sorting can alter original indices. If you must return positions in the **original array**, store original indices alongside elements before sorting, or build an appropriate index. Post-sort indices are not pre-sort indices.

### 9.2. Comparison Semantics and Lookup Keys

In Python, `==` is defined by the data type. Two distinct objects can still compare equal by content. If a problem asks "is it the exact same object?", that differs from checking `value == target`.

~~~python
a = [[1, 2], [3, 4]]
target = [1, 2]

assert a[0] == target
assert a[0] is not target
~~~

In a product system, "find product with ID 42" and "find product named 'Pen'" also differ: IDs may be unique, whereas names can collide. Choose clearly **which key** is searched; if the key is non-unique, the algorithm must specify whether it returns one or multiple records.

### 9.3. Floating-Point Numbers and Special Values

With floating-point numbers, some arithmetic operations have representation rounding error:

~~~python
x = 0.1 + 0.2
assert x != 0.3
~~~

If a problem requires "approximately equal" within a **tolerance threshold**, the comparison must be designed explicitly. Do not use binary search or a hash map built on exact equality and assume it solves approximate matching.

`NaN` values are even subtler: under IEEE 754, equality comparison between NaN and itself evaluates to false. Thus, if data may contain NaN, state a specific detection policy—such as using `math.isnan`—and define an ordering if binary search is used. "Sorted" must be understood with respect to the **consistent ordering relation** the algorithm actually uses.

### 9.4. Data Coming from Disk or Network

If the array is actually a database column, a disk file, or out-of-RAM storage, fetching `a[i]` may trigger I/O, page faults, or service calls. Then real cost depends on storage and buffering mechanics, not just RAM step counts. An O(1) Big-O bound for array access does **not** prove constant wall-clock latency.

Conversely, an O(n) sequential scan over a contiguous array sometimes benefits from memory/cache locality; an expected O(1) hash table lookup may still touch scattered memory locations. Do not choose a structure solely from Big-O notation, especially for small datasets or infrequent operations.

## 10. Real-World Scenario: Lesson List on a Learning Platform

A platform has 100,000 lessons. Each lesson has `lesson_id`, `title`, and `duration`. The UI needs to fetch the i-th lesson in a display list; the API needs to open a lesson by ID; users also want to search for lessons with a specific title.

**Requirement A — Read the i-th lesson in display order.** An array holding IDs in display order lets you get the ID at `order[i]` in O(1) for valid i. If record contents live in an ID → lesson map, the follow-up lookup has expected O(1) cost.

**Requirement B — Open a lesson by ID.** You should not scan a 100,000-element array on every open if ID lookups are frequent. A hash table `by_id` can look up IDs in expected O(1), trading construction cost and auxiliary space.

**Requirement C — Search by title.** If titles can duplicate, `title -> one_id` risks overwriting entries. Decide whether to return a **list of IDs** or use a search index suited to exact match, prefix, or full-text queries. Each query kind requires a different mechanism.

~~~python
lessons = [
    {"id": "DS-001", "title": "Mảng", "duration": 35},
    {"id": "DS-002", "title": "Stack", "duration": 25},
    {"id": "DS-003", "title": "Mảng", "duration": 45},
]

# An array preserves display order; a map supports fast lookup by ID.
order = [lesson["id"] for lesson in lessons]
by_id = {lesson["id"]: lesson for lesson in lessons}

# Another index serves exact lookup by title (which may duplicate).
by_title = {}
for lesson in lessons:
    by_title.setdefault(lesson["title"], []).append(lesson["id"])

assert by_id[order[1]]["title"] == "Stack"
assert by_id["DS-003"]["duration"] == 45
assert by_title["Mảng"] == ["DS-001", "DS-003"]
~~~

**Invariants under updates:**

1. Every ID in `order` must have a corresponding record in `by_id`.
2. Each unique ID in `by_id` must identify exactly one lesson.
3. The lists in `by_title` must reflect the current titles of the records.
4. If duplicate IDs in display order must be prevented, `order` must also maintain uniqueness.
5. When adding, deleting, renaming, or reordering, all related indices must be updated in sync.

This multi-index pattern fits when there are **distinct access patterns**. However, adding indices increases memory usage and update cost. With only a few dozen lessons and rare lookups, an array with linear search can be significantly simpler.

## 11. Workflow for Choosing a Search Strategy

Answer these questions in order:

1. **Does the input give an index or only a value?** If a valid index is known, read `a[i]` in O(1). If only a value is given, a search algorithm is required.
2. **Does the array have a reliable order?** If not, linear scan is the baseline. If yes, consider binary search.
3. **Is one result or all results needed?** With duplicates, "return first index" differs from "return all indices".
4. **How many searches vs. how many updates?** Many searches on rarely changing data can amortize preprocessing via sorting or map construction; frequent mutations make positional indices costly to sync.
5. **What are the memory constraints?** Linear search needs no large auxiliary structure; a hash index requires O(n) extra memory.
6. **What properties does the key have?** Hashable keys, totally ordered keys, duplicate keys, or approximate matching? The method must match the comparison relation.
7. **Must results preserve original index meaning?** Sorting, inserting, or deleting in an array can alter positions even though record IDs stay the same.

Clear decision rules of thumb:

- "Exactly one query on an unsorted array" → usually **O(n) linear scan**.
- "Sorted array, many exact queries" → **O(log n) binary search**.
- "Very frequent exact ID lookups, rarely changing data" → consider a **hash table** with expected O(1) lookup, trading preprocessing and memory.
- "Range queries plus continuous updates" → consider an **ordered structure** such as a balanced search tree or specialized index.
- "Need the highest-priority element" → a **heap** serves extremum retrieval; a heap does not by itself provide fast arbitrary-value search.
- "Need relationships between objects" → that is a **graph** query pattern, distinct from searching a value in an array.

## 12. Common Conceptual Pitfalls

**Pitfall 1: "Array access is O(1), so finding a number in an array is also O(1)."** Fetching by known index is completely different from finding the index of a value whose position is unknown.

**Pitfall 2: "If the value is 7, just read `a[7]`."** An element's value is not its index. An element holding 7 can live anywhere or not exist at all.

**Pitfall 3: "Using binary search is always O(log n)."** First the array must be suitably ordered. If you must sort from scratch, include the O(n log n) sorting cost.

**Pitfall 4: "Because the data is sorted, insertion is also O(log n)."** Finding the insertion position can be O(log n), but shifting elements in a dynamic array to insert is still typically O(n).

**Pitfall 5: "The search found an index, so the value is unique."** Multiple positions can hold the same value. Specify whether first, last, or all occurrences are required.

**Pitfall 6: "Keeping an extra map is free."** Building a map takes expected O(n) time and O(n) memory; when the array changes, secondary indices may need updates or rebuilding.

**Pitfall 7: "A search returning −1 can be passed straight into `a[-1]`."** In Python, index `-1` means the last element. Always check the search result before indexing.

**Pitfall 8: "O(1) is guaranteed faster than O(n) on every real dataset."** Big-O describes asymptotic growth. For small n, scanning contiguous memory can outperform building/querying an index; weigh constant factors, locality, memory, and query frequency.

## 13. Practice Exercises

### Exercise 1 — Reading Indices vs. Searching Values

Given `a = [4, 7, 4, 9, 4]`. Determine: `a[3]`; the first index containing 4; all indices containing 4; and the count of 8.

**Answer:** `a[3] == 9`; first index with 4 is 0; all indices are `[0, 2, 4]`; occurrence count of 8 is 0.

### Exercise 2 — Linear Search Comparison Counts

On `[11, 6, 14, 2, 9]`, count the comparisons when sequentially searching for the first occurrence of 11, 2, and 20.

**Answer:** 11 takes 1 comparison; 2 takes 4 comparisons; 20 is absent so it takes 5 comparisons to conclude not found. These correspond to best, intermediate, and worst cases.

### Exercise 3 — Spotting a Violated Precondition

Someone calls `bisect_left([9, 2, 7, 4], 7)` and assumes they found the position of 7. Identify the bug and give two fixes.

**Answer:** The array is not sorted ascending, violating `bisect_left`'s precondition. You can linear-scan the original array, or sort under the appropriate order first and then binary-search (if original indices must be kept, save original indices beforehand).

### Exercise 4 — Building an Index with Duplicates

Write code to build `positions` for `a = ["A", "B", "A", "C", "B"]` so that `positions["A"] == [0, 2]` and `positions["B"] == [1, 4]`. What are the build and lookup costs?

**Suggested Answer:**

~~~python
a = ["A", "B", "A", "C", "B"]
positions = {}

for i, value in enumerate(a):
    positions.setdefault(value, []).append(i)

assert positions["A"] == [0, 2]
assert positions["B"] == [1, 4]
~~~

Building takes expected O(n) time and O(n) space. Looking up one dictionary entry is expected O(1); outputting k indices adds O(k).

### Exercise 5 — Stale Index

Given `a = ["A", "B", "C"]` and position map `{"A": 0, "B": 1, "C": 2}`. After `a.insert(0, "X")`, is the map still valid? If not, what should it become?

**Answer:** No. Old indices shifted right: the updated map must be `{"X": 0, "A": 1, "B": 2, "C": 3}`. If positions change often, a persistent `id -> record` map combined with an ID-order array may suit better than `value -> index`.

### Exercise 6 — One Million Elements and Many Queries

You have one million unsorted integers. You only need to search for value x **once**. Later the requirements change: there will be **hundreds of thousands** of exact queries, while the array barely updates. Propose solutions for both scenarios and state the tradeoffs.

**Hint:** For a single query, an O(n) linear scan is simple and avoids large auxiliary space. For very many queries, consider building a hash map/set in expected O(n) time and O(n) space for expected O(1) existence checks; if range queries are needed, a sorted array + binary search may fit better. If all original indices matching x are required, the index must store lists of positions instead of a single position.

## 14. Summary

**Indexed access** answers "what is the element at position i?" and, for arrays supporting random access, costs O(1) when i is valid. **Value-based search** answers "where does value x occur?"; if the array is unsorted and lacks supporting structure, linear scanning takes O(n) in the worst case.

You can alter search cost by adding structure to the data: **sorting** for O(log n) binary search, or **indexing** for faster key lookups across many queries. Yet both sorting and indexing incur upfront cost, memory overhead, and maintenance when data changes.

When choosing a solution, clearly identify **whether the input is an index or a value**, **whether duplicates exist**, **whether the array is sorted**, **the frequency of searches vs. updates**, and **whether original order/indices must be preserved**. That is the foundation for selecting arrays, hash tables, trees, or other structures suited to your problem.
