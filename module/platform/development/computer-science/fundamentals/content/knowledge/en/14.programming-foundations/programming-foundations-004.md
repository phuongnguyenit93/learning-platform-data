# Loops, Termination Conditions, and Data Traversal Patterns

A program needs to iterate through lessons to calculate an average score, find incomplete lessons, validate input data, or read pages of results from an API. The solution usually shares the same structure: **repeat an operation**, **update state**, **check a condition**, and **stop when the goal is reached**. However, a small bug such as missing the last element, forgetting to update a control variable, or mutating a list while iterating over it can cause the program to return wrong results or never terminate.

A **loop** (*loop/iteration*) is a control structure that allows executing a block of statements multiple times. To use loops properly, we must understand not only `for` and `while` syntax, but also **invariants**, **termination conditions**, **traversal order**, **processing cost**, and **the relationship between iteration state and updated data**.

This lesson belongs to the **Programming Foundations** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, a program building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate across operating systems, networks, databases, and real-world problems. The main examples use **Python 3.10+**; core ideas transfer to other languages with corresponding syntax.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish iterating over **known elements** from iterating **until a condition is met**; choose `for` or `while` appropriately.
2. Explain the three parts of a loop: **initialization**, **condition/element source**, and **progress update**.
3. Write and verify **loop invariants** and **progress measures** (*loop variant/ranking function*) to reason about correctness and termination.
4. Use `range` with half-open intervals `[start, stop)`, handle 0-based indexing, and avoid **off-by-one** errors.
5. Traverse lists, tuples, strings, dictionaries, sets, matrices, and iterators in ways suited to data semantics.
6. Apply `enumerate`, `zip`, `break`, `continue`, `for...else`, aggregations, and **early exit**.
7. Recognize patterns such as **two pointers**, **sliding window**, **filter/map**, **reverse traversal**, and **nested loops**.
8. Evaluate time, memory, I/O operations, safety when mutating data, and risks of data streams **that may not terminate**.
9. Design tests for empty collections, single elements, duplicates, unreachable conditions, and stop/cancel requests.

## 2. General Model of a Loop

A loop can be described with four components:

```text
Initial state
       |
       v
Check condition / fetch next element
       |
       +-- No more work --> Terminate
       |
       v
Execute loop body
       |
       v
Update progress state
       |
       +------------------> Return to check step
```

**Loop state** may include index `i`, an accumulated sum, a visited set, retry count, or a data reader position. A loop may also have side effects on objects, files, or external systems.

Three essential questions before writing one:

- **What is each iteration processing?** An element, an index, a pair, a data page, or an event?
- **After that iteration, what has definitely progressed?** Did the index increase, unprocessed items decrease, reader cursor advance, or system state change?
- **When is it allowed to stop?** All items processed, answer found, threshold reached, end of data, cancellation signal received, or retry limit exceeded?

### 2.1. Looping Does Not Just Mean "Running Many Times"

A correct loop must perform **meaningful work according to specification**. For instance, a program that loops 100 times and returns 0 always terminates, yet fails to solve a summation problem. Conversely, a program that computes sums accurately on small inputs might still suffer an **infinite loop** on boundary cases.

Loop correctness requires both:

1. **Partial correctness:** if it terminates, the final state satisfies the postcondition.
2. **Termination:** the program finishes on inputs within the domain where termination is promised.

## 3. `for` and `while`: Choosing by Loop Control

In Python, `for` steps through elements of an **iterable** one by one; `while` checks a **conditional expression** before each iteration.

### 3.1. `for` When You Have a Collection of Elements to Traverse

```python
lessons = ["logic", "algorithms", "data-structures"]

for lesson in lessons:
    print("Reviewing:", lesson)
```

As long as the list is not modified in a way that affects the iterator while running, each element is yielded in list order. There is no need to manage an index manually when the goal is simply reading each item.

`for` can also iterate over `range`, files, tuples, dicts, sets, and on-demand iterators. **Not every iterable has a known or finite count.** An iterator designed to yield infinitely can still prevent a `for` loop from ending on its own.

### 3.2. `while` When Iteration Count Depends on a Condition

```python
remaining = 5
while remaining > 0:
    print("Remaining:", remaining)
    remaining -= 1

assert remaining == 0
```

Here:

- **Initialization:** `remaining=5`.
- **Continuation condition:** `remaining>0`.
- **Progress:** `remaining-=1` on each iteration.
- **Termination:** when `remaining=0`, the condition is false.

If you forget to decrement `remaining`, the condition stays true and the program can loop forever.

### 3.3. Comparison

| Criterion | `for` | `while` |
| --- | --- | --- |
| Control mechanism | Fetches next element from iterable | Checks condition before each iteration |
| Best suited for | Traversing elements, `range`, iterators | Retrying until condition met, boundary search, signal-driven reads |
| Iteration count | Determined by iterable; may be unknown beforehand | Determined by state and condition |
| Common risks | Wrong slice/order, mutating container while iterating, infinite iterators | Forgetting progress update, wrong stop condition |
| Normal termination | Iterable exhausted | Condition becomes false |

Do not treat `for` as "always safe" or `while` as "always dangerous." Correctness depends on **data source, condition, and invariants**.

## 4. `range`, 0-Based Indexing, and Half-Open Intervals

In Python, `range(start, stop, step)` generates evenly spaced integers; **start is inclusive, stop is exclusive**. `step` defaults to 1 and cannot be 0.

```python
assert list(range(5)) == [0, 1, 2, 3, 4]
assert list(range(2, 7)) == [2, 3, 4, 5, 6]
assert list(range(1, 8, 2)) == [1, 3, 5, 7]
assert list(range(5, 0, -2)) == [5, 3, 1]
assert list(range(0)) == []
```

An array with `n` elements has valid indices `0,1,...,n-1`; this is why:

```python
items = [10, 20, 30]
for i in range(len(items)):
    assert items[i] == (i + 1) * 10
```

Do not use `range(len(items)+1)` and access `items[i]` on every iteration, because the final iteration has `i=len(items)`, out of bounds.

### 4.1. Why Are Half-Open Intervals `[lo, hi)` Useful?

With `0 ≤ lo ≤ hi ≤ n`:

- The segment contains `hi - lo` elements.
- The segment is empty when `lo==hi`.
- It splits at `mid` into `[lo,mid)` and `[mid,hi)` with no overlap and no gap.
- It maps directly to `items[lo:hi]` and many divide-and-conquer algorithms.

Example:

```python
data = ["A", "B", "C", "D", "E"]
lo, mid, hi = 0, 2, len(data)

assert data[lo:mid] == ["A", "B"]
assert data[mid:hi] == ["C", "D", "E"]
assert data[lo:mid] + data[mid:hi] == data
```

### 4.2. Table of Common Boundary Bugs

| Intent | Correct way | Easy mistake |
| --- | --- | --- |
| Iterate `n` elements by index | `range(n)` | `range(n+1)` |
| Iterate indices from a to b, **inclusive** of b | `range(a,b+1)` for step 1 | Using `range(a,b)` |
| Reverse iterate indices n−1 down to 0 | `range(n-1,-1,-1)` | `range(n-1,0,-1)` skips index 0 |
| Iterate segment `[lo,hi)` | `range(lo,hi)` | Using condition `i<=hi` |
| Iterate non-negative even numbers less than n | `range(0,n,2)` | Ignoring edge `n=0` or odd n |

The right condition should follow from **index-domain specification**, not just testing on a few familiar sizes.

## 5. Loop State, Invariants, and Postconditions

A **loop invariant** is a property that must hold **before the start of every iteration**, including before the first iteration and upon normal loop exit. It is the tool for proving an algorithm neither skips items nor misaccumulates.

Example computing `a[0]+...+a[n-1]`:

```python
def sum_items(a: list[int]) -> int:
    total = 0
    i = 0

    while i < len(a):
        total += a[i]
        i += 1

    return total


assert sum_items([]) == 0
assert sum_items([2, -1, 5]) == 6
```

### 5.1. Formulating the Invariant

With `n=len(a)` unchanged throughout the loop:

```text
I(i,total):
    0 <= i <= n
    total = sum of elements a[0], a[1], ..., a[i-1].
```

When `i=0`, the empty prefix has sum 0. On each iteration, we add exactly `a[i]` and increment i; the invariant continues to hold for the longer prefix.

### 5.2. Three-Step Proof

1. **Initialization:** `i=0,total=0`, so the invariant holds.
2. **Maintenance:** if the invariant holds and `i<n`, adding `a[i]` and incrementing i makes total equal to the sum of the prefix of length `i+1`.
3. **Termination:** the condition `i<n` is false, which with `0≤i≤n` yields `i=n`. The invariant gives `total=sum(a[0:n])`, matching the postcondition.

This proves **partial correctness**. For **total correctness**, we must also prove the loop terminates.

### 5.3. A "True" Statement That Is Too Weak

"`total` is always an integer" may be a valid invariant when every element is an integer, yet it is **insufficient** to deduce the final sum is right. An invariant must connect **the current state to the desired result**.

## 6. Proving Termination with a Progress Measure

One way to prove a loop terminates is to exhibit a **measure** (*variant/ranking function*) taking values in a set with no infinite descending chains, and **strictly decreasing after every iteration** while the loop continues.

In `sum_items`:

```text
V(i) = n - i.
```

On each iteration `i<n`, so `V(i)>0`; after incrementing i, V decreases by 1. Since n is constant, there is no infinite descending chain in non-negative integers. The loop stops after n iterations.

### 6.1. Common Progress Measures

| Loop pattern | Suitable measure |
| --- | --- |
| `i` increases up to n | `n - i` |
| `remaining` decreases to 0 | `remaining` |
| Interval `[lo,hi)` shrinks | `hi - lo` |
| Two pointers move inward | `right - left + 1` while valid range remains |
| Finite worklist, no new work added | Number of unprocessed items |
| Algorithm processing unvisited vertices in a finite graph | Number of unmarked vertices |

For loops whose **external data sources continuously generate items**, a finite measure does not always exist. In those cases, the contract must specify **external stop conditions**, `timeout`, cancellation signals, or work limits.

### 6.2. Mistake: Updates Not Moving Toward the Stop Condition

```python
# Wrong if intending to count up to 10:
# i = 0
# while i < 10:
#     i -= 1        # Smaller i keeps the condition true.
```

This loop does not terminate over mathematical integers. Testing only the first few iterations cannot turn a wrong condition into a right one.

### 6.3. Avoid Stopping Loops with Exact Float Equality

```python
# Error-prone due to floating-point representation:
# x = 0.0
# while x != 1.0:
#     x += 0.1
```

Decimal fractions like `0.1` are not represented exactly in standard binary floating-point; the program may never hit `x==1.0`. If you want to iterate exactly 10 times, use an **integer counter**:

```python
values = [i / 10 for i in range(11)]
assert len(values) == 11
assert values[0] == 0.0
assert values[-1] == 1.0
```

If a problem truly requires stopping at a floating-point threshold, specify the allowed tolerance, direction of progress, and iteration cap. An `epsilon` threshold **cannot substitute** for proof of progress or resource limits.

## 7. Direct Iteration vs. Index-Based Iteration

For sequential data, you do not always need to access elements by position:

```python
scores = [70, 85, 90]

for score in scores:
    print(score)
```

Direct iteration expresses "process each value" clearly and works with **iterables that do not support indexing**.

### 7.1. Use Indices When You Need Positions

```python
scores = [70, 85, 90]
for i in range(len(scores)):
    print(i, scores[i])
```

`range(len(...))` is useful when you need neighbor elements, synchronization with another array, or mutating elements at specific positions.

### 7.2. `enumerate` Provides Both Position and Value

```python
lessons = ["logic", "algorithms", "data-structures"]

numbered = list(enumerate(lessons, start=1))
assert numbered == [
    (1, "logic"),
    (2, "algorithms"),
    (3, "data-structures"),
]
```

`enumerate` avoids manually incrementing a counter variable:

```python
for order, lesson in enumerate(lessons, start=1):
    print(f"Lesson {order}: {lesson}")
```

**The `start=1` parameter only shifts the displayed ordinal**, not the real list indices in memory. If you need to index `lessons[index]`, use start=0 or convert accordingly.

### 7.3. Iterating Strings and Characters

```python
text = "A🙂B"
assert list(text) == ["A", "🙂", "B"]
assert len(text) == 3
```

In Python, one step over a `str` typically yields one **Unicode code point**, not guaranteed to match a **complete user-perceived character** (*grapheme cluster*). A combining mark or complex emoji sequence can consist of multiple code points. If requirements count visible characters, use an appropriate grapheme segmentation tool, not just `len(str)`.

## 8. Iterating Multiple Sequences with `zip` and Handling Length Mismatches

Suppose we have student IDs and matching scores:

```python
ids = ["sv-01", "sv-02", "sv-03"]
scores = [8, 7, 9]

pairs = list(zip(ids, scores))
assert pairs == [
    ("sv-01", 8),
    ("sv-02", 7),
    ("sv-03", 9),
]
```

By default, `zip` **stops at the shortest iterable**:

```python
assert list(zip(["a", "b", "c"], [1, 2])) == [
    ("a", 1), ("b", 2)
]
```

If data **must match in element count**, stopping silently can hide bugs. With Python 3.10+:

```python
try:
    list(zip(["a", "b", "c"], [1, 2], strict=True))
except ValueError:
    pass  # Expected: lengths do not match.
else:
    raise AssertionError("Should detect length mismatch")
```

`zip(strict=True)` detects length mismatches **once iterators are consumed far enough to reveal them**. If the caller breaks early before reaching the mismatch, the exception may not occur yet; therefore consume results according to contract when full validation is desired.

### 8.1. Lockstep Iteration Does Not Mean Parallel Execution

`zip` pairs elements at **the same position** across multiple iterables sequentially. It **does not** run work simultaneously on multiple CPUs or threads. In introductory problems, "iterating two arrays in parallel" usually means advancing two iterators together, not **parallel execution**.

## 9. Traversal and Aggregation Patterns

**Accumulation** (*accumulation/fold/reduction*) updates a summary state after each element.

### 9.1. Counting Elements Matching a Condition

```python
def count_passed(scores: list[int], threshold: int) -> int:
    count = 0
    for score in scores:
        if score >= threshold:
            count += 1
    return count


assert count_passed([50, 70, 90, 45], 60) == 2
assert count_passed([], 60) == 0
```

Invariant: after processing the first k elements, `count` equals the number of elements in **that prefix** with score at least the threshold.

### 9.2. Computing Average, Handling Empty Lists

```python
def average(scores: list[float]) -> float | None:
    total = 0.0
    count = 0

    for score in scores:
        total += score
        count += 1

    if count == 0:
        return None
    return total / count


assert average([4.0, 6.0, 8.0]) == 6.0
assert average([]) is None
```

You cannot divide `0/0` when the array is empty. Returning `None` is a **contract choice**; another API might raise an error or return a result object representing missing data.

### 9.3. Finding the Maximum Value

```python
def maximum(values: list[int]) -> int | None:
    if not values:
        return None

    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best


assert maximum([-9, -2, -10]) == -2
assert maximum([]) is None
```

Choosing `best=0` fails on arrays of all negative numbers. An alternative that avoids slicing is iterating `for value in values` after pulling the first element via an iterator; with a `list`, slicing here creates an `O(n)` shallow reference copy of the remaining elements, though scanning the whole array remains `O(n)` time.

### 9.4. Complexity

With n elements and each check/update taking `O(1)`:

- Counting, summing, finding max: `O(n)` time.
- Accumulator variables like `count`, `total`, `best`: `O(1)` auxiliary space.
- Storing a full new result list may require `O(n)` space.

Never assume every element is cheap: iterating n records and making a **network/DB query** per record has a completely different cost model.

## 10. Linear Search and Early Stopping

A search often does not need to scan everything once a matching element is found.

```python
def find_first(values: list[int], target: int) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None


assert find_first([8, 3, 8, 2], 8) == 0
assert find_first([8, 3, 8, 2], 2) == 3
assert find_first([8, 3, 8, 2], 7) is None
assert find_first([], 3) is None
```

`return` immediately exits **the entire function**, not just the loop. When not found, the loop ends naturally and the function returns `None`.

### 10.1. Best and Worst Cases

If the first element matches, only one comparison is needed: **`Θ(1)`**. If the element is absent or at the end, all n elements must be scanned: **`Θ(n)`**. Hence **worst-case time is `Θ(n)`**, while actual time depends on the target's position.

### 10.2. Finding All Positions Without Early Stopping

```python
def find_all(values: list[int], target: int) -> list[int]:
    positions: list[int] = []
    for index, value in enumerate(values):
        if value == target:
            positions.append(index)
    return positions


assert find_all([8, 3, 8, 2], 8) == [0, 2]
```

Changing from "find first position" to "find all" changes the **postcondition**, **ability to stop early**, and **output memory cost**.

## 11. `break`, `continue`, `pass`, and the Loop `else` Clause

Three keywords have distinct meanings:

- `break`: exits **the innermost enclosing loop** immediately.
- `continue`: skips the rest of **the current iteration**, moving to the next iteration.
- `pass`: a no-op statement; **does not** advance to the next iteration or exit the loop.

### 11.1. `continue` Example

```python
values = [3, -1, 5, -4, 2]
total_positive = 0

for value in values:
    if value <= 0:
        continue
    total_positive += value

assert total_positive == 10
```

### 11.2. `break` Example

```python
events = ["ok", "ok", "error", "ok"]
processed = 0

for event in events:
    if event == "error":
        break
    processed += 1

assert processed == 2
```

### 11.3. `for...else` in Python

The `else` clause of `for` (and `while`) executes when the loop **completes normally**, without hitting `break`. It **does not** mean "if the `if` condition inside the loop was false."

```python
def contains(values: list[int], target: int) -> bool:
    for value in values:
        if value == target:
            break
    else:
        return False   # No break occurred.
    return True


assert contains([4, 5, 6], 5) is True
assert contains([4, 5, 6], 7) is False
assert contains([], 7) is False
```

`continue` by itself **does not prevent `else`** from running. A `return` statement exits the function, so execution does not reach `else`. An unhandled exception also leaves the loop without running the loop's `else` clause normally.

### 11.4. `break` in Nested Loops

```python
matrix = [[1, 2], [3, 4]]
for row in matrix:
    for value in row:
        if value == 2:
            break  # Only exits for value, not for row.
```

If you want to exit **both** loops once found, usually extract a **function** and use `return`, or use a state variable with clear control conditions.

## 12. Reverse Traversal, Mutating Lists, and Risk of Skipping Elements

A common bug is **deleting list elements while iterating forward**:

```python
# Avoid doing this:
# values = [1, 2, 2, 3]
# for value in values:
#     if value == 2:
#         values.remove(value)
#
# The list shrinks and remaining elements shift indices;
# a forward iterator can skip elements that needed processing.
```

### 12.1. Safe Way: Build a New Result List

```python
values = [1, 2, 2, 3]
filtered = [value for value in values if value != 2]

assert values == [1, 2, 2, 3]
assert filtered == [1, 3]
```

If allocating a new list is permitted, this is usually the clearest approach. Time cost `O(n)` and output memory `O(n)` when most elements are kept.

### 12.2. If You Must Delete In Place, Iterate Indices Backwards

```python
values = [1, 2, 2, 3]

for i in range(len(values) - 1, -1, -1):
    if values[i] == 2:
        del values[i]

assert values == [1, 3]
```

Reverse traversal avoids **skipping unvisited indices** because deleting at index i only shifts elements **to the right of i**, while indices smaller than i have not yet been visited. However, each `del values[i]` in the middle of an array may shift many elements; if done repeatedly, total time can reach **`O(n²)`**.

### 12.3. In-Place Compaction with Two Indices

For filtering a list in place while preserving order, a more efficient technique uses **read** and **write** pointers:

```python
def remove_all_in_place(values: list[int], banned: int) -> None:
    write = 0
    for read in range(len(values)):
        value = values[read]
        if value != banned:
            values[write] = value
            write += 1
    del values[write:]


data = [1, 2, 2, 3, 2, 4]
remove_all_in_place(data, 2)
assert data == [1, 3, 4]
```

**Invariant:** after processing the first `read` elements, the slice `values[0:write]` contains exactly the **unremoved** elements from the prefix read so far, in their original order. Each element is read once, and `del` removes only a **contiguous tail**, so total time is `O(n)` under Python's dynamic array model, with `O(1)` auxiliary space.

This shows that understanding **invariants and operation costs** matters more than simply picking "forward" vs. "backward" traversal.
## 13. Nested Loops and Traversing Multi-Dimensional Data

A loop inside another loop can iterate over **all pairs of elements**, all matrix cells, or all combinations of choices. Distinguish **how many times the inner loop runs per outer iteration**.

### 13.1. Row-by-Row Matrix Traversal

```python
matrix = [
    [1, 2, 3],
    [4, 5, 6],
]

total = 0
for row in matrix:
    for value in row:
        total += value

assert total == 21
```

If a matrix has `r` rows, each with `c` elements, and addition is `O(1)`, total time is **`Θ(r·c)`**. For **uneven row lengths** (*ragged matrix*), actual cost is `Θ(Σ len(row))`, not necessarily `Θ(r·c)` with a fixed c.

### 13.2. Getting Both Row and Column Coordinates

```python
positions: list[tuple[int, int, int]] = []

for row_index, row in enumerate(matrix):
    for col_index, value in enumerate(row):
        positions.append((row_index, col_index, value))

assert positions == [
    (0, 0, 1), (0, 1, 2), (0, 2, 3),
    (1, 0, 4), (1, 1, 5), (1, 2, 6),
]
```

Do not index `matrix[i][j]` with a `j` range assumed uniform across all rows if data can be ragged; `enumerate(row)` visits only existing cells.

### 13.3. Complexity Is Not Always n²

```python
n = 5
count = 0
for i in range(n):
    for j in range(i):
        count += 1

assert count == 10
```

The inner loop runs `0,1,...,n-1` iterations depending on i. Total iterations:

```text
0 + 1 + 2 + ... + (n-1)
= n(n-1)/2
= Θ(n²).
```

Yet if the inner loop always runs a **fixed 3 times** for each i, total work is `Θ(n)`. **Do not count `for` keywords to conclude complexity; count the actual total iterations.**

### 13.4. Enumerating All Distinct Pairs

```python
values = ["A", "B", "C", "D"]
pairs = []

for i in range(len(values)):
    for j in range(i + 1, len(values)):
        pairs.append((values[i], values[j]))

assert pairs == [
    ("A", "B"), ("A", "C"), ("A", "D"),
    ("B", "C"), ("B", "D"), ("C", "D"),
]
```

With n elements, the number of unordered pairs of two distinct indices is `n(n-1)/2`. If the task requires **listing every pair**, the output size itself is `Θ(n²)` in general; you cannot optimize enumeration time down to `O(n)` while still outputting all pairs.

## 14. Two Pointers: Many Steps Yet Still Linear Total Time

The **two pointers** technique maintains two positions in a sequence and moves them according to data-dependent rules. Many problems can thus avoid nested loops checking all pairs.

### 14.1. Example: Finding Two Elements in a Sorted Sequence Summing to Target

**Precondition:** the integer sequence is sorted in non-decreasing order. Find **two distinct positions** summing to `target`.

```python
from collections.abc import Sequence


def two_sum_sorted(
    values: Sequence[int], target: int
) -> tuple[int, int] | None:
    left = 0
    right = len(values) - 1

    while left < right:
        current = values[left] + values[right]
        if current == target:
            return left, right
        if current < target:
            left += 1
        else:
            right -= 1

    return None


assert two_sum_sorted([1, 2, 4, 7, 11], 9) == (1, 3)
assert two_sum_sorted([1, 1], 2) == (0, 1)
assert two_sum_sorted([2], 4) is None
assert two_sum_sorted([], 0) is None
```

### 14.2. Why Can One End Be Eliminated?

Because the sequence is sorted:

- If `values[left]+values[right] < target`, then pairing `values[left]` with any position **at most right** also gives a sum **no greater than the current sum**. Position left cannot participate in any solution within the remaining window, so left can be incremented.
- If the sum is **greater than target**, pairing `values[right]` with any position **at least left** also gives a sum **no smaller than the current sum**. Position right cannot participate in any remaining solution, so right can be decremented.

Each step removes at least one position from consideration without missing any valid pair. When `left ≥ right`, two distinct positions no longer remain.

### 14.3. Progress Analysis

Measure:

```text
V = right - left
```

While the loop runs (`left<right`), V is positive. Every non-returning iteration increments left **or** decrements right, so V decreases by at least 1. The loop stops after at most `n-1` iterations. **Time `O(n)`, auxiliary space `O(1)`.**

**Note:** the elimination proof relies on the **sorted** precondition. If input is unsorted, pointer movement can miss valid solutions; sort first or use another approach.

## 15. Sliding Window: Reusing Results Across Contiguous Segments

A **sliding window** uses boundaries to manage a contiguous segment of a sequence. Instead of recomputing all elements for every segment, we typically **remove the element leaving the window** and **add the element entering**.

### 15.1. Fixed-Size Window of k Elements

**Problem:** given an integer array and `1 ≤ k ≤ n`, find the maximum sum of a contiguous segment of length exactly k, along with the earliest starting index in case of ties.

```python
def max_window_sum(values: list[int], k: int) -> tuple[int, int]:
    if isinstance(k, bool) or not isinstance(k, int):
        raise ValueError("k must be an integer")
    if not 1 <= k <= len(values):
        raise ValueError("k must be in range 1..len(values)")

    window_sum = sum(values[:k])
    best_sum = window_sum
    best_start = 0

    for right in range(k, len(values)):
        window_sum += values[right]
        window_sum -= values[right - k]

        start = right - k + 1
        if window_sum > best_sum:
            best_sum = window_sum
            best_start = start

    return best_sum, best_start


assert max_window_sum([2, 1, 5, 1, 3, 2], 3) == (9, 2)
assert max_window_sum([-5, -3, -8], 1) == (-3, 1)
assert max_window_sum([4, 4, 4], 2) == (8, 0)
```

In the first example, segments of length 3 have sums `8,7,9,6`, so the result is sum 9 starting at index 2.

**Invariant:** before each comparison with `best_sum`, `window_sum` is the sum of **exactly the k elements of the current window**. To shift the window right by one position, add the new element at `right` and subtract the leaving element at `right-k`.

Initialization takes `O(k)`, followed by `n-k` iterations of constant work each. **Time `O(n)`**, without needing `O(k)` memory to store each window; slicing `values[:k]` in Python creates a temporary `O(k)` list. If strict `O(1)` auxiliary space is needed, sum the first k elements by index without slicing.

### 15.2. Variable-Length Window and Monotonic Conditions

Another variant seeks the **shortest length** of a segment whose sum is at least target. With **non-negative values** and `target > 0`, we can expand the window with the right pointer and shrink from the left whenever the threshold is met.

```python
def min_length_sum_at_least(
    values: list[int], target: int
) -> int | None:
    if isinstance(target, bool) or not isinstance(target, int) or target <= 0:
        raise ValueError("target must be a positive integer")
    if any(
        isinstance(x, bool) or not isinstance(x, int) or x < 0
        for x in values
    ):
        raise ValueError("Elements must be non-negative integers")

    left = 0
    current_sum = 0
    best: int | None = None

    for right, value in enumerate(values):
        current_sum += value

        while current_sum >= target:
            length = right - left + 1
            if best is None or length < best:
                best = length

            current_sum -= values[left]
            left += 1

    return best


assert min_length_sum_at_least([2, 1, 5, 2, 3, 2], 7) == 2
assert min_length_sum_at_least([1, 1, 1], 5) is None
assert min_length_sum_at_least([], 1) is None
```

### 15.3. Why Doesn't the Inner `while` Loop Make It `O(n²)`?

The `right` pointer visits n elements exactly once. The `left` pointer **only advances**, never moves backward, and advances at most n times across **the entire algorithm**. Thus, despite `while` being nested inside `for`, the total number of `while` iterations is `O(n)`, not n iterations per right step. **Total time `O(n)`, auxiliary space `O(1)`**, excluding the input structure.

This reasoning is called **amortized analysis**: counting the total number of times a pointer moves across the entire execution rather than multiplying worst-case inner counts at each position.

**The non-negative assumption is essential.** With negative numbers, expanding the window can decrease the sum and shrinking can increase it; the monotonic one-way logic above no longer guarantees finding the right solution. A different algorithm or stronger precondition is required.

## 16. Iterators, Generators, and On-Demand Data

An **iterable** is an object capable of providing an iterator. An **iterator** remembers traversal state and returns the next element on request; when exhausted, it raises `StopIteration` per Python's protocol.

```python
items = [10, 20]
iterator = iter(items)

assert next(iterator) == 10
assert next(iterator) == 20
assert next(iterator, "END") == "END"
```

`for` uses the iterator protocol and handles exhaustion automatically. When reusing the same **exhausted** iterator, do not expect it to reset to the beginning:

```python
it = iter([2, 4, 6])
assert list(it) == [2, 4, 6]
assert list(it) == []
```

### 16.1. Generators Produce Elements Only When Requested

```python
def passing_scores(scores: list[int], threshold: int):
    for score in scores:
        if score >= threshold:
            yield score


it = passing_scores([55, 90, 70, 40], 60)
assert next(it) == 90
assert list(it) == [70]  # 90 was already consumed.
```

A generator avoids materializing the whole result list if the caller only needs the first few items. Yet if the caller immediately runs `list(generator)`, all results are still stored, using memory proportional to output size.

### 16.2. Infinite Generators

```python
def natural_numbers():
    n = 0
    while True:
        yield n
        n += 1


numbers = natural_numbers()
assert [next(numbers) for _ in range(4)] == [0, 1, 2, 3]
```

The `natural_numbers` generator **has no built-in endpoint**. Do not call `list(natural_numbers())`: the program will keep collecting data indefinitely until interrupted or out of resources. Enforce a **consumption limit** by count, time, signal, or explicit condition.

## 17. Reading Files and Streaming Data

A file can be iterated line by line instead of loading the entire content into memory:

```python
from io import StringIO

stream = StringIO("cs-01\nlogic-01\n")
lessons = []

for line in stream:
    lessons.append(line.rstrip("\n"))

assert lessons == ["cs-01", "logic-01"]
```

In programs reading real files, use `with open(...) as f` so the resource is closed when leaving scope; remember in practice to choose encoding, handle malformed lines, bound sizes, and treat input as untrusted.

### 17.1. Reading Until a *Sentinel*

Some read APIs use the convention "return an empty string at end of data." With `readline` on a text file object:

```python
from io import StringIO

stream = StringIO("first\nsecond\n")
lines = []

while True:
    line = stream.readline()
    if line == "":
        break
    lines.append(line.rstrip("\n"))

assert lines == ["first", "second"]
```

Python also supports `iter(callable, sentinel)`: calling callable repeatedly until the result **equals sentinel**.

```python
stream = StringIO("A\nB\n")
lines = [line.rstrip("\n") for line in iter(stream.readline, "")]
assert lines == ["A", "B"]
```

Choosing a sentinel must match the **API contract**. If `None` or `""` is also a valid data value, do not mistake it for end-of-stream; use a distinct status or unique sentinel object.

### 17.2. Streaming Does Not Automatically Mean Constant Memory

Reading line by line avoids holding **the entire input file**, yet if you immediately `append` every line into `lines`, result memory still grows with line count.

If you only need a count:

```python
stream = StringIO("A\nB\nC\n")
count = 0
for _line in stream:
    count += 1

assert count == 3
```

This case uses **`O(1)` auxiliary space** for the counter outside I/O buffers. The difference lies in **the output and data retained**, not merely whether `for` or `while` was used.

## 18. Traversing Dictionaries, Sets, and Mutating During Iteration

In Python, a dict iterates directly over its **keys**; in modern Python versions, dict iteration order reflects **insertion order**. `items()` yields key/value pairs.

```python
progress = {
    "cs-01": "done",
    "logic-01": "pending",
}

for lesson_id, status in progress.items():
    print(lesson_id, status)
```

### 18.1. Iterating a Dict by Intent

| Traversal style | Yielded each step |
| --- | --- |
| `for key in mapping` | Key |
| `for key in mapping.keys()` | Key |
| `for value in mapping.values()` | Value |
| `for key, value in mapping.items()` | Key/value pair |

If you only need values, do not re-lookup by key on every step. If you need both key and value, `items()` directly states intent.

### 18.2. Do Not Change Dict Size While Directly Iterating Over It

```python
# Avoid doing this:
# for key in progress:
#     if progress[key] == "pending":
#         del progress[key]
#
# Python may raise RuntimeError because dict size
# changed during iteration.
```

One solution is to **iterate over a copy of the key list**:

```python
progress = {
    "cs-01": "done",
    "logic-01": "pending",
    "db-01": "pending",
}

for key in list(progress):
    if progress[key] == "pending":
        del progress[key]

assert progress == {"cs-01": "done"}
```

`list(progress)` creates an `O(n)` copy of the keys, decoupling the keys being traversed from size changes in the dict. In some problems, a cleaner option is **building a new dict** with a comprehension:

```python
progress = {"cs-01": "done", "logic-01": "pending"}
kept = {key: status for key, status in progress.items()
        if status != "pending"}
assert kept == {"cs-01": "done"}
```

### 18.3. Sets Do Not Have Business-Meaningful Iteration Order

```python
completed = {"cs-01", "db-01", "logic-01"}
assert set(completed) == completed
```

Do not rely on `set` iteration order to decide "which lesson was completed first." A set models **membership**, not event chronology. If stable display order is needed, iterate over `sorted(completed)` and pay the sorting cost; if historical order is needed, store it in an appropriate structure from the start.

## 19. State-Control Loops and Sentinels

Sometimes a `while` loop drives a small **state machine**:

```text
NOT_READY -> RUNNING -> COMPLETED
               |
               +------> FAILED
```

Points to clarify:

- Which state transitions are permitted?
- Which states are **terminal**?
- What does an iteration do when **no transition occurs**?
- Are timeouts, retry caps, or cancellation signals needed?

### 19.1. Example: Retrying Up to k Attempts

```python
from collections.abc import Callable


def try_up_to(check: Callable[[], bool], max_attempts: int) -> bool:
    if (
        isinstance(max_attempts, bool)
        or not isinstance(max_attempts, int)
        or max_attempts < 0
    ):
        raise ValueError("max_attempts must be a non-negative integer")

    attempt = 0
    while attempt < max_attempts:
        attempt += 1
        if check():
            return True
    return False


calls = 0

def succeed_on_third() -> bool:
    global calls
    calls += 1
    return calls >= 3


assert try_up_to(succeed_on_third, 5) is True
assert calls == 3
assert try_up_to(lambda: True, 0) is False
```

`max_attempts - attempt` decreases by one per iteration, bounding **the number of calls to `check`**. However, if **a single call to `check()` hangs**, an iteration limit does not impose a timeout on that call. You need a timeout at **the I/O operation layer** or an appropriate cancellation mechanism.

### 19.2. Beware of Unbounded Retries

```python
# Dangerous when the call can always fail:
# while not send_request():
#     pass
```

Such a loop can **busy-wait** and burn CPU, flood the network with requests, or never exit. Retries generally require:

- A total attempt limit or deadline.
- Distinguishing **retryable** errors from **non-retryable** errors.
- Appropriate wait intervals and **backoff**.
- **Idempotency** control if the operation has external effects.
- Handling cancellation signals and recording the final error.

## 20. Traversing Paginated Data Over an API

Many APIs do not return all data at once; instead they provide **pages** and a **next-page cursor**. A loop processes each page until the API signals no more data.

Model example:

```text
GET first page -> items [A,B], next="page-2"
GET page-2     -> items [C],   next="page-3"
GET page-3     -> items [],    next=None
End of data.
```

Do not assume "an empty page means the end" if the API contract differs; some APIs return an empty page alongside a valid cursor to continue. Likewise, never treat repeating the same cursor as progress.

### 20.1. Paginator with Page Cap and Repeated-Cursor Detection

```python
from collections.abc import Callable


def collect_pages(
    fetch_page: Callable[[str | None], tuple[list[str], str | None]],
    max_pages: int = 100,
) -> list[str]:
    """Illustrates pagination; performs no actual network access."""
    if (
        isinstance(max_pages, bool)
        or not isinstance(max_pages, int)
        or max_pages <= 0
    ):
        raise ValueError("max_pages must be a positive integer")

    results: list[str] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()

    for _ in range(max_pages):
        items, next_cursor = fetch_page(cursor)
        results.extend(items)

        if next_cursor is None:
            return results

        if next_cursor == cursor or next_cursor in seen_cursors:
            raise RuntimeError("Repeated pagination cursor")

        seen_cursors.add(next_cursor)
        cursor = next_cursor

    raise RuntimeError("Exceeded maximum allowed pages")


pages: dict[str | None, tuple[list[str], str | None]] = {
    None: (["A", "B"], "page-2"),
    "page-2": (["C"], "page-3"),
    "page-3": ([], None),
}

def mock_fetch(cursor: str | None) -> tuple[list[str], str | None]:
    return pages[cursor]


assert collect_pages(mock_fetch) == ["A", "B", "C"]
```

### 20.2. State and Stopping Conditions

State includes `cursor`, seen cursors, pages traversed, and accumulated items. Three ways to end:

1. **Success:** `next_cursor is None` per the API contract.
2. **Structural error:** cursor repeats; no sign of valid progress.
3. **Safety cap:** `max_pages` exhausted without an end marker.

A page limit guarantees **no infinite loop at the loop level**, but does not guarantee each `fetch_page` call finishes: the I/O call still needs a **timeout**. Also check the real API's cursor rules: if a cursor can legitimately repeat, choose another progress measure or stall-detection mechanism.

### 20.3. Data Consistency Across Pages

If records are inserted or deleted between pages, you may encounter duplicates, skipped items, or inconsistent versions. Using an iterator correctly **does not solve** this by itself.

When business logic needs a consistent dataset, you may need a **snapshot**, versioned data, keyset pagination with clear rules, or an appropriate transaction. If approximate real-time display suffices, the contract may allow changes during traversal.

## 21. Loops, Cancellation, and Event-Processing Systems

A server or event consumer may have a loop designed to **run continuously**:

```text
while service_is_running:
    receive event or wait for work
    process one unit of work
    acknowledge / update state
```

This is not automatically an "infinite loop bug." If the specification says the service runs until told to stop, the termination condition is an **external signal**.

### 21.1. Controlled Shutdown

A real work-processing program must specify:

1. **Stop accepting new work** when shutdown is requested.
2. **Finish or cancel** in-flight work according to policy.
3. **Acknowledge work** only after reaching a valid result.
4. **Release resources** such as connections, files, and locks.
5. **Do not record fake success** if an operation actually failed.

For example, a consumer reading from a queue without a stop mechanism can block forever waiting for data. Depending on the library and environment, use timeouts, sentinels, cancellation signals, or queue-close APIs.

### 21.2. Asynchronous Loops

In Python `asyncio`, waiting on I/O typically uses `await`:

```python
# Sketch, assuming async_queue and handle are already defined.
# async def consume(async_queue):
#     while True:
#         item = await async_queue.get()
#         try:
#             await handle(item)
#         finally:
#             async_queue.task_done()
```

This is **not yet a production-ready consumer**: if `handle` fails you must decide whether to retry, report an error, or move to a *dead-letter queue*; if the coroutine is cancelled, handle that properly too. `asyncio.Queue` coordinates coroutines within an event loop and is not a durable message broker by itself.

### 21.3. System Load and Busy Loops

A `while True` loop checking a condition very quickly without waiting can consume substantial CPU. For external events, prefer **blocking wait/await**, signals, or proper schedulers rather than repeatedly polling "is data here yet?".

If event arrival rate exceeds processing rate, implement **backpressure**, queue limits, rejection, or additional resource allocation. Loop syntax alone does not resolve overload.

## 22. Loops and Recursion: Two Ways to Express Repetition

Some problems can be written with either a loop or recursion. For example, summing from 1 to n:

```python
def sum_iterative(n: int) -> int:
    total = 0
    for value in range(1, n + 1):
        total += value
    return total


def sum_recursive(n: int) -> int:
    if n == 0:
        return 0
    return n + sum_recursive(n - 1)


assert sum_iterative(5) == 15
assert sum_recursive(5) == 15
```

**Precondition:** n is a non-negative integer; the illustrative code does not check this itself. In a unit-cost arithmetic model:

- Both perform `Θ(n)` basic steps.
- The `for` version needs `Θ(1)` auxiliary space for the accumulator.
- The direct recursive version uses `Θ(n)` call frames in a runtime without tail-call optimization.

Python has a recursion depth limit, so direct recursion can hit `RecursionError` for large n; loops are usually preferable for simple linear tasks.

### 22.1. Not Every Recursion Should Be Replaced by One `for` Loop

Tree recursion, divide-and-conquer algorithms, and state-space search can have **multiple child branches**. To simulate them iteratively, you sometimes need an **explicit stack or queue** to hold pending subproblems.

Thus, "converting recursion to a loop" can eliminate runtime call-stack frames, yet **does not eliminate the algorithm's need to store state**.

## 23. Time and Space Analysis of Traversal Patterns

To analyze accurately, first define `n` as the input element count, `m` as another dimension (if any), and assume each comparison/data update has constant cost.

| Traversal pattern | Typical time | Auxiliary space (excluding stored output) |
| --- | --- | --- |
| Sequential scan of n elements | `Θ(n)` | `O(1)` |
| Linear search, stopping when found | Best `Θ(1)`, worst `Θ(n)` | `O(1)` |
| Two independent loops of n iterations each | `Θ(n)` | `O(1)` |
| Two nested loops of n iterations each | `Θ(n²)` | `O(1)` |
| Traversing an r × c matrix | `Θ(rc)` | `O(1)` |
| Sorted sequence with monotonic two pointers | `O(n)` | `O(1)` |
| Sliding window where each boundary only advances | `O(n)` | `O(1)` when designed without slicing |
| Filtering into a new list | `O(n)` | `O(n)` for output |
| Sort then traverse | Typically `O(n log n)` with a suitable sort | Depends on sorting algorithm |
| Unbounded infinite iterator traversal | No finite termination time | May be `O(1)` or grow depending on state |

**Output memory** must be counted if the program retains the full output. A generator producing items on demand can save memory, but converting it to a large list consumes memory accordingly.

### 23.1. I/O Cost Dominates Syntax Cost

Consider:

```python
# Sketch:
# for learner in learners:
#     score = db.query_score(learner.id)
#     report.append(score)
```

Even with just one `for`, the program can issue **n DB queries**, each incurring significant latency. At larger scale, **batching**, joins, or in-DB aggregation may be needed. Performance analysis must account for **work per iteration**, not just iteration count.

### 23.2. Beware of Repeated Copying in String Concatenation

```python
# Avoid this approach for large text data:
# text = ""
# for part in parts:
#     text = text + part
```

If each step allocates a new string and copies the entire prefix, cost can grow with cumulative prefix length and become quadratic for many small parts. The usual pattern is collecting parts and calling `"".join(parts)` to build the result.

## 24. Testing Loops with Boundaries, Invariants, and Reference Models

**Testing** finds defects on concrete inputs; it does not replace general proof, yet is essential for verifying code adheres to its contract.

### 24.1. Mandatory Test Categories to Consider

| Test case | Purpose |
| --- | --- |
| Zero elements | No invalid `a[0]` access; function handles empty input per contract |
| One element | Catches `<` vs. `<=` off-by-one boundary bugs |
| Duplicate elements | Verifies finding **first**, **all**, or deduplicating |
| No element matches | Checks natural exit path, `for...else`, or returning `None` |
| Answer at start/end | Verifies early exit and that the last element is not missed |
| All negative, all zero | Catches wrong sum/max initialization |
| Very large input | Checks performance, memory, and progress |
| Unreachable stop condition | Tests iteration cap, timeout, and cancellation |
| Mutating data while traversing | Catches aliasing, skipped items, index shifts |
| Single-use iterator | Catches accidentally re-iterating after exhaustion |

### 24.2. Property-Based Thinking

For `remove_all_in_place`, beyond comparing a single hardcoded output, you can check:

```python
cases = [
    [],
    [2],
    [1, 2, 2, 3],
    [2, 2, 2],
    [-1, 0, 2, 4, 2],
]

for case in cases:
    actual = case.copy()
    remove_all_in_place(actual, 2)

    expected = [value for value in case if value != 2]
    assert actual == expected
    assert 2 not in actual
```

`expected` serves as a **simple reference model** to cross-check the in-place implementation. Matching across many test inputs raises confidence, though it does not prove all inputs; the invariant in Section 12.3 explains why order is preserved.

### 24.3. Checking Termination

For index-based loops, assertions can be placed during development:

```python
def count_down(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")

    turns = 0
    remaining = n
    while remaining > 0:
        old = remaining
        remaining -= 1
        assert 0 <= remaining < old
        turns += 1

    return turns


assert count_down(0) == 0
assert count_down(4) == 4
```

Assertions surface violations at runtime, but **do not rely on assertions that can be disabled** as the sole guard for untrusted input. Contract checks at API boundaries should use proper error handling.

## 25. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| `range(n+1)` then accessing `a[i]` | Access past last index | Remember `[0,n)` |
| Forgetting to update `while` control variable | Can loop infinitely | Identify a decreasing measure |
| Stopping on exact float `==` | Easily misses exact threshold | Use integer counters, inequality thresholds, and caps |
| Running `for` on an infinite iterator expecting it to end | Program never finishes on its own | Enforce consumption limits |
| Confusing `break` with `continue` | Exits whole loop instead of skipping one iteration, or vice versa | Make control flow explicit |
| Reading `for...else` as "if's else" | Mispredicts branch taken | `else` runs when no `break` occurred |
| Deleting items during forward list iteration | Skips items or shifts indices | Build a new result, iterate backward, or compact with two indices |
| Adding/deleting dict keys while iterating | May raise errors or iterate unstably | Iterate over a key snapshot or build a new dict |
| Assuming sets have order | Unstable display or business processing | Use list/tuple or sort |
| `zip` stops at shortest sequence unchecked | Silently drops tail of longer sequence | Use `zip(strict=True)` when lengths must match |
| Assuming two nested loops are always `O(n²)` | Misjudges algorithms with monotonic pointers | Count total updates |
| Using two pointers on unsorted data | Can miss valid solutions | Check preconditions or change algorithm |
| Using variable sliding window with negatives unchecked | Monotonicity argument breaks | State preconditions or use another algorithm |
| Paginating when cursor does not advance | Infinite page loop | Detect repeated cursors, cap pages |
| Putting a `timeout` on outer loop while I/O call hangs | Deadline fails to bound individual calls | Put timeouts on blocking operations |
| Issuing n DB queries for n items ignoring cost | Slow despite a single `for` loop | Batch/aggregate, analyze I/O |
| Checking only return value, not whether input was mutated | Side-effect or aliasing bugs | Test state invariants too |

## 26. Practice Exercises with Answers

### Exercise 1 — Boundaries of `range`

**Prompt:** Given `values=[10,20,30,40]`. Write a loop printing indices `0,1,2,3` and corresponding values. Explain why `range(len(values)+1)` fails when indexing the array.

**Answer:**

```python
values = [10, 20, 30, 40]
for i in range(len(values)):
    print(i, values[i])
```

`len(values)=4`, so valid indices are `0..3`. `range(5)` also yields index 4, raising `IndexError` when reading `values[4]`.

### Exercise 2 — Summation Loop Invariant

**Prompt:** For `a=[3,5,7]`, a `while` loop starts with `i=0,total=0`, adding `a[i]` and incrementing i each turn. Write the invariant.

**Answer:** Before each iteration, `0≤i≤len(a)` and `total` equals the sum of `a[0:i]`. Base case i=0 has sum 0. Each step adds element i, maintaining the invariant. When i=len(a), total=15.

### Exercise 3 — Proving Termination

**Prompt:** Consider `while remaining > 0: remaining -= 2` with initial remaining a non-negative integer. Does it terminate? What measure fits?

**Answer:** Yes, because remaining decreases by 2 each step while the condition holds, eventually becoming less than or equal to 0. A fitting measure while the loop runs is `max(remaining,0)` or remaining turns `ceil(remaining/2)`. Do not assume the final value is always 0: if remaining starts odd, it ends at −1.

### Exercise 4 — `continue` and `break`

**Prompt:** From `[1,2,3,4,5]`, sum only odd numbers and stop before considering any number greater than 4. What is the result?

**Reference answer:**

```python
total = 0
for x in [1, 2, 3, 4, 5]:
    if x > 4:
        break
    if x % 2 == 0:
        continue
    total += x

assert total == 4  # 1 + 3
```

### Exercise 5 — Reverse Traversal

**Prompt:** Write a `range` generating indices `4,3,2,1,0`.

**Answer:** `range(4,-1,-1)`. The stop value `-1` is excluded so 0 is still generated.

### Exercise 6 — `enumerate` and Positions

**Prompt:** Given `lessons=["A","B","C"]`, produce `[(1,"A"),(2,"B"),(3,"C")]` without manually incrementing a counter.

**Answer:** `list(enumerate(lessons,start=1))`. `start=1` shifts the displayed ordinal, not the original indices.

### Exercise 7 — Mismatched Data in `zip`

**Prompt:** Two arrays of IDs and scores have different lengths. Why can default `zip(ids,scores)` hide data bugs? What should you use in Python 3.10+?

**Answer:** `zip` stops when the shortest iterable runs out; leftover items in the longer array are not paired. Use `zip(ids,scores,strict=True)` and **consume the iterator fully** to catch `ValueError` on mismatch.

### Exercise 8 — Linear Search

**Prompt:** Write a function returning **the last index** equal to target, or `None` if absent.

**Reference answer:**

```python
def find_last(values: list[int], target: int) -> int | None:
    for i in range(len(values) - 1, -1, -1):
        if values[i] == target:
            return i
    return None


assert find_last([5, 1, 5, 2], 5) == 2
assert find_last([], 5) is None
```

Worst case remains `O(n)`, auxiliary space `O(1)`.

### Exercise 9 — Two Pointers

**Prompt:** Given sorted sequence `[1,2,4,7,11]` and target=9, trace left/right pointers until finding a solution.

**Answer:** Start `left=0,right=4`: `1+11=12>9`, so decrement right to 3. Next `1+7=8<9`, so increment left to 1. `2+7=9`, return `(1,3)`. Both pointers move monotonically, so time is `O(n)`.

### Exercise 10 — Fixed Window

**Prompt:** Given `[2,1,5,1,3,2]` and k=3, what are the window sums? Why don't we re-add three numbers every time?

**Answer:** The sums are `8,7,9,6`. When shifting by one position, take the old sum, **subtract the leaving element**, and **add the entering element**; computing each new window takes `O(1)` operations, `O(n)` total.

### Exercise 11 — Nested Loops and Complexity

**Prompt:** An outer loop runs n times; for each i, the inner loop runs exactly i times. What is the total inner iteration count?

**Answer:** `Σ(i=0..n−1)i=n(n−1)/2=Θ(n²)`. If the inner loop instead advances a monotonic pointer across **the entire algorithm**, count total real increments; never assume quadratic just because `while` is nested inside `for`.

### Exercise 12 — Mutating Data During Iteration

**Prompt:** Why can `for x in values` with `values.remove(x)` when `x==2` skip consecutive 2s?

**Answer:** Removing an element shifts later elements left, while the iterator's next position may still advance; the element shifted into the vacated slot is skipped. Use a **comprehension to build a new list** or **read/write two-index compaction**.

### Exercise 13 — Exhausted Iterator

**Prompt:** Explain the result of `it=iter([1,2]); a=list(it); b=list(it)`.

**Answer:** `a=[1,2]`, `b=[]` because `it` is the same iterator already exhausted after the first pass. To iterate again, create a new iterator from a **re-iterable iterable** such as a list.

### Exercise 14 — Stopping Condition in Pagination

**Prompt:** An API keeps returning `next_cursor="page-2"` after `"page-2"` was already read. If code only checks `next_cursor is None`, what happens?

**Answer:** It can loop on one page forever, issuing excessive network requests, duplicating data, and growing memory. Detect repeated cursors, cap pages/iterations, enforce I/O timeouts, and follow an explicit data contract.

### Exercise 15 — Stopping and Cancelling a Consumer

**Prompt:** A consumer waits on a work queue for the lifetime of a service. It has no fixed iteration count. Is this always an infinite-loop bug?

**Answer:** No. If the spec requires the service to run continuously, the loop only stops on a **shutdown signal** or policy error. Design **cancellation, shutdown, timeouts**, handling of in-flight work, and resource cleanup for controlled termination.

## 27. Checklist for Designing Reliable Loops

Before writing and after editing a loop, check step by step:

1. **What is the input?** Fixed sequence, set, single-use iterator, file, paginated API, or continuous stream?
2. **What traversal order is needed?** Left-to-right, reverse, by index, by pairs, level-by-level, or unordered?
3. **What is the postcondition?** One result, all results, a count, a sum, or a state update?
4. **Why choose `for` or `while`?** Is it driven by an element source or a dynamic condition?
5. **What state must be maintained?** Indices, accumulators, visited set, two pointers, page cursor?
6. **What invariant holds before each iteration?** Tie it to the postcondition to be proved.
7. **What makes progress?** Which measure decreases or which processed count increases?
8. **When does it terminate normally?** Data exhausted, found, threshold met, limit reached, or signal received?
9. **What are the boundary cases?** Empty, one element, duplicates, negatives, zero, last element, invalid input?
10. **Are there side effects on the data being traversed?** Shared state or concurrent access?
11. **What is the per-iteration cost?** `O(1)` access, copying, string concatenation, allocation, DB query, or I/O?
12. **What if it might never stop?** How are timeouts, limits, cancellation, and backpressure handled?

### Quick Reference Table

| Concept | Core idea |
| --- | --- |
| `for` | Pulls elements one by one from an iterable via the iterator protocol |
| `while` | Repeats as long as the condition holds |
| `range` | Integer sequence with **exclusive** stop |
| `enumerate` | Yields ordinal and element pairs |
| `zip` | Pairs iterables positionally; defaults to stopping at the shortest |
| `break` | Exits the nearest enclosing loop |
| `continue` | Skips the rest of the current iteration |
| `for...else` | `else` runs if the loop finishes normally without `break` |
| Loop invariant | Property maintained across every iteration |
| Termination measure | Quantity decreasing over a domain with no infinite descending chains |
| Two pointers | Two indices moved by rules to shrink the search space |
| Sliding window | Updates the state of a contiguous segment as boundaries shift |
| Iterator | Supplies the next element; may be single-use |
| Sentinel | Special value/state signaling end of data or stop |
| Backpressure | Limiting work production rate when processing cannot keep up |

## 28. Conclusion

**Loops** are one of the most fundamental tools for processing data, yet writing them right goes beyond choosing `for` or `while`. A reliable loop needs **clear initial state, an invariant linked to the result, provable progress, and appropriate termination conditions**. These rules prevent both wrong-result bugs and non-terminating executions.

Direct traversal, index traversal, `enumerate`/`zip`, iterators, two pointers, and sliding windows are **distinct processing models**. Each has its own preconditions and costs: sorted sequences enable certain elimination rules in two pointers; non-negative numbers ensure monotonicity in some variable-length windows; infinite iterators require consumption limits; mutating data during traversal can drop elements or break invariants.

In real systems, loops also interact with **memory, DB queries, API pagination, queues, timeouts, cancellation, and concurrent state**. By identifying exactly what each iteration processes, what is guaranteed, how progress occurs, and what the true cost is, you can build programs that are **correct**, **testable**, and **aligned with the resource limits** of the operating environment.
