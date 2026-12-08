# Hand-Tracing Algorithms and Finding Edge Cases Before Writing Code

An algorithm can look reasonable when read top-to-bottom and still fail when a list is empty, when an element is at the end of the list, or when a loop condition is off by one. **Manual tracing** (hand-tracing) is the practice of simulating each assignment, comparison, and state transition on small data. **Edge-case analysis** is the practice of deliberately choosing inputs likely to expose false assumptions before writing a program.

In the **Fundamentals Practice** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, these two skills connect algorithmic thinking to how a computer actually executes a program: variables hold state, conditional expressions determine which branch runs, indices locate data positions, and loops terminate only when the stopping condition is met. They also help design tests for code that processes files, searches data, queries sorted results, or computes numerical figures.

## 1. Objectives and Conventions

After this lesson, you will be able to:

- Interpret an algorithm in terms of **inputs, preconditions, state, update rules, stopping condition, and outputs**.
- Build an accurate step-by-step trace table for each loop iteration, including unexecuted branches and early return statements.
- Explain a simple **loop invariant** and verify whether an algorithm makes progress toward termination.
- Construct edge cases for data size, element position, special values, comparison conditions, and index bounds.
- Write a small test suite with expected results determined **from the problem requirements**, before running code.

Examples use an array A of length n; indices start at **0**. If n > 0, valid indices are 0, 1, ..., n − 1. The notation **[lo, hi)** denotes a half-open interval containing lo but **excluding** hi; the interval length is hi − lo. The operator **//** computes integer floor division. Algorithms are first described in pseudocode; corresponding Python code appears later.

## 2. Establishing a "Contract" for an Algorithm Before Tracing

Consider the requirement: *Find the first position where x appears in array A; if x is absent, return −1.*

| Component | Question to Determine |
|---|---|
| Input | Array A and target value x |
| Precondition | Elements of A can be compared with x; A is **not required** to be sorted |
| Output | Smallest index i such that A[i] = x, or −1 if no such index exists |
| Changing state | Index i of the element currently being inspected |
| Termination condition | x is found, or all n elements have been checked |
| Special cases | Empty A returns −1; multiple occurrences of x must return the **first** position |

This contract matters because an algorithm returning an arbitrary position of x may still "find x" yet **fail to satisfy** the first-position requirement. Likewise, returning 0 when x is not found is wrong because 0 is a valid index.

To trace, follow this rhythm:

1. Record the **initial state**: values of all variables that will change, input values, and valid index range.
2. Read the exact **condition** of the loop or branch; if the condition is false, do not pretend to execute the loop body.
3. For each iteration, record the **state before**, comparison, chosen branch, and **state after**. Specifically note whether a return statement executes or an out-of-bounds access occurs.
4. Upon stopping, verify that the returned value matches the contract and explain **why** the stopping condition was triggered.
5. Repeat with intentionally varied data: empty, single-element, value at start/end, no match, duplicates.

Never silently edit the code while tracing. If you spot a bug, record the trace that triggers the bug first, then propose a fix; that way you identify the exact root cause.

## 3. Example 1 — Linear Search: Early Return

Pseudocode:

~~~text
search_first(A, x):
    for i = 0, 1, ..., len(A) - 1:
        if A[i] == x:
            return i
    return -1
~~~

Choose A = [8, 3, 3, 10], x = 3. When the loop starts, i = 0. Each row in the table corresponds to **one element check**, not one line of code.

| Step | i | A[i] | A[i] == 3? | Action |
|---|---:|---:|---|---|
| 1 | 0 | 8 | False | Advance to i = 1 |
| 2 | 1 | 3 | True | Return **1**, terminate |

There is no step i = 2, even though A[2] also equals 3: the **return** statement terminates the function immediately. This detail enforces the "first" property of the result.

**Invariant to maintain:** before inspecting the element at index i, all indices smaller than i have been checked and none contain x. When A[i] = x is encountered, i is therefore the smallest matching index. If the loop ends without returning, no element matches and −1 is correct.

Continue tracing with A = [8, 3, 3, 10], x = 5: all four comparisons are false; the loop finishes before executing `return -1`. With A = [], n = 0 so the loop body **executes zero times**, and the function returns −1 without accessing A[0].

Each element is inspected at most once, so worst-case time complexity is **O(n)** and auxiliary space is **O(1)**. Complexity alone does not tell us whether boundary bugs exist; a trace table checks execution behavior step by step.

## 4. Example 2 — Accumulating Results Across Iterations

Not every algorithm stops as soon as it finds a matching element. Let us sum the **positive and even** integers in A:

~~~text
sum_positive_even(A):
    total = 0
    for value in A:
        if value > 0 AND value % 2 == 0:
            total = total + value
    return total
~~~

With A = [−2, 0, 4, 7, 6], both conditions must hold. Record `total` **before and after** each iteration:

| Step | value | value > 0? | Even? | total before | total after |
|---|---:|---|---|---:|---:|
| Init | — | — | — | — | 0 |
| 1 | −2 | False | Yes | 0 | 0 |
| 2 | 0 | False | Yes | 0 | 0 |
| 3 | 4 | True | Yes | 0 | 4 |
| 4 | 7 | True | No | 4 | 4 |
| 5 | 6 | True | Yes | 4 | **10** |

The result is 10. Zero is even but **not positive**, and −2 is also even but not positive. Changing the condition to **OR** would violate the contract.

**Invariant:** after processing the first k elements, `total` equals the exact sum of positive even numbers in A[0:k]. Initially k = 0 and the sum of an empty set is 0. Each step adds an element only when it satisfies both conditions, so the invariant continues to hold. When k = n, the invariant is the desired output.

Inputs to test right away: A = [] yields 0; A = [0] yields 0; A = [−4, −2] yields 0; A = [2] yields 2; A = [1, 3, 5] yields 0. These examples distinguish "even" from "positive even" while testing accumulator initialization.

## 5. Example 3 — Binary Search: Half-Open Intervals and Duplicates

Suppose A **is sorted in ascending order** and may contain equal values. We still want the **first position** with value x. To handle duplicates, find the first position with value **greater than or equal to x**, then check whether it actually equals x.

~~~text
first_index_sorted(A, x):
    lo = 0
    hi = len(A)                # hi is outside the candidate interval

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(A) AND A[lo] == x:
        return lo
    return -1
~~~

Note that **hi starts at n**, not n − 1. During execution, only A[mid] is accessed with lo ≤ mid < hi ≤ n; A[hi] is never accessed. Computing the midpoint as `lo + (hi - lo) // 2` also avoids overflow from `lo + hi` in languages with fixed-width integers.

Trace A = [1, 3, 3, 6, 9, 12], x = 3. The values of lo and hi in the first two columns are **before updating**; the last two columns are **after updating**.

| Iteration | lo | hi | mid | A[mid] | Comparison with x = 3 | new lo | new hi |
|---|---:|---:|---:|---:|---|---:|---:|
| 1 | 0 | 6 | 3 | 6 | 6 ≥ 3 ⇒ hi = mid | 0 | 3 |
| 2 | 0 | 3 | 1 | 3 | 3 ≥ 3 ⇒ hi = mid | 0 | 1 |
| 3 | 0 | 1 | 0 | 1 | 1 < 3 ⇒ lo = mid + 1 | 1 | 1 |

At this point lo = hi = 1, so the loop stops. Since A[1] = 3, the function returns **1**. Stopping immediately upon seeing A[mid] = x in iteration 2 happens to find 1 in this example; on longer arrays with duplicates, stopping early fails to guarantee the **first position**. The branch `hi = mid` retains `mid` itself so searching continues to the left.

The invariant can be stated as: **every index before lo holds a value strictly less than x, and every index from hi onward holds a value greater than or equal to x**. The interval [lo, hi) still contains unclassified indices. Initially no index is excluded. Because A is ascending, a single comparison against A[mid] suffices to discard the corresponding half-interval without skipping the first index that could satisfy A[i] ≥ x.

**Why is termination guaranteed?** When lo < hi, `mid` always lies in [lo, hi). If A[mid] < x, `lo` increases by at least 1; otherwise `hi` decreases by at least 1. The interval length `hi - lo` therefore **strictly decreases** on every iteration and cannot become negative. When the two bounds meet, `lo` is the first index where A[i] ≥ x, or n if all values are smaller than x.

The final check **lo < len(A)** must not be omitted: if x is larger than every element, `lo` ends at n, and A[n] is out of bounds. If A is empty, lo = hi = 0, the loop never runs, and the result is −1.

| A | x | Expected Result | Reason for Testing |
|---|---:|---:|---|
| [] | 3 | −1 | Empty array |
| [3] | 3 | 0 | Single element, found |
| [3] | 2 | −1 | Single element, not found |
| [1, 3, 3, 6, 9, 12] | 3 | 1 | Value appears multiple times |
| [1, 3, 3, 6, 9, 12] | 4 | −1 | Value lies between elements but does not exist |
| [1, 3, 3, 6, 9, 12] | 12 | 5 | Value at end of array |
| [1, 3, 3, 6, 9, 12] | 100 | −1 | Final lo equals n |

Binary search runs in **O(log n)** time and uses **O(1)** auxiliary memory. **The precondition that A is ascending is mandatory**: if A is unsorted, discarding half an interval is invalid. Unsorted inputs must be handled per system requirements (e.g., rejected, sorted on a copy, or routed to linear search), rather than treated as normal test cases for binary search on valid data.

## 6. Catching Off-by-One Errors with Minimal Inputs

Another problem: *Are there two adjacent equal elements in A?* The following pseudocode contains a bug:

~~~text
has_adjacent_equal_bug(A):
    for i = 0, 1, ..., len(A) - 1:
        if A[i] == A[i + 1]:
            return true
    return false
~~~

Trace with A = [5]. Since n = 1, the first iteration has i = 0; the expression needs A[0] and **A[1]**. Yet the only valid index is 0. The algorithm triggers an **out-of-bounds access error** before it can return false. With A = [2, 3], the first iteration compares two different elements; at i = 1, the algorithm again accesses A[2] and fails.

The last adjacent pair in an n-element array has indices **n − 2 and n − 1**. Thus the starting index of a pair must satisfy i + 1 < n, equivalently i < n − 1:

~~~text
has_adjacent_equal(A):
    for i = 0, 1, ..., len(A) - 2:
        if A[i] == A[i + 1]:
            return true
    return false
~~~

If n < 2, the loop index sequence is empty and the result is false. With [2, 3], only i = 0 runs and the result is false; with [2, 2], the first comparison returns true. In Python, the equivalent loop is **for i in range(len(A) - 1)**: the upper bound of `range` is excluded.

The lesson here is that a **good edge case must exercise the suspicious expression**. A large array with a duplicate pair near the front may return true early, hiding the `A[i + 1]` bug. A single-element array or two distinct elements exposes the bug immediately.

## 7. Finding Edge Cases Systematically

You do not need to invent huge random arrays. First inspect **branch conditions, loop bounds, assignments, and preconditions**, then pick an input on each side of every boundary.

| Boundary to Check | Representative Data | Questions to Answer |
|---|---|---|
| Size | n = 0, 1, 2, many elements | Does it read the first/last element when empty? Does the loop take at least one step? |
| Result position | Start, middle, end, absent | Does it skip the first/last element? Does it return a wrong default value? |
| Uniqueness | None, one, multiple matches; all identical values | Do we need the first, last, or any matching element? |
| Comparison values | Less than, equal to, greater than threshold | Are `<` and `≤`, `>` and `≥`, or `AND` and `OR` confused? |
| Special values | 0, negative, positive; min/max if domain is bounded | Does accumulator initialization skew the result? Could division by 0 occur? |
| Loop state | Zero iterations, exactly one iteration, many iterations | Does the stopping condition guarantee progress? |
| Input constraints | Valid right at boundary, invalid | What assumptions does the algorithm rely on: sorted array, integers only, non-empty data...? |
| Representation limits | Large indices, large sums in fixed integer types | Can overflow or precision loss occur in the target language? |

**Distinguish three kinds of inputs:**

- **Normal valid cases:** e.g., searching for 3 in [1, 3, 6].
- **Valid edge cases:** e.g., searching for 3 in [], [3], or [3, 3] when the contract allows empty arrays and duplicate elements.
- **Precondition-violating inputs:** e.g., running binary search on [6, 1, 3]. A separate handling policy must be defined; you cannot silently expect the algorithm to guarantee correct results.

A quick way to pick test cases is **equivalence partitioning**: inputs in the same partition are expected to behave alike, while values right on the boundary between partitions readily expose bugs. For `value > 0`, test −1, 0, 1. For `i + 1 < n`, test n = 0, 1, 2. For `A[mid] < x`, test `A[mid]` less than, equal to, and greater than `x`.

When selecting edge cases, write down the **expected result before running the code**. If expected results are merely copied from the program under test, a bug in the program can turn into a false "correct answer".

## 8. Practice Workflow Before Writing Code

A concise workflow applicable to exercises, interviews, or production features:

1. **Specify:** state inputs, outputs, indexing, format, valid data, and the meaning of "not found".
2. **Choose small data:** few elements, yet enough to trigger every important branch; derive expected answers from the specification.
3. **Hand-trace:** build a table of before/after state per iteration, recording comparisons, branches, return values, or errors.
4. **Check invariant and termination:** after each step, what remains true? What quantity decreases or increases toward the stopping point?
5. **Build an edge-case matrix:** empty, single-element, two-element, duplicates, not found, start/end, equal threshold; add cases specific to preconditions.
6. **Code and test:** implement the analyzed pseudocode faithfully; compare actual output against expected output. If they differ, reproduce the case via a trace table to locate the first diverging step.

To illustrate the final step, here is the Python version of binary search from Section 5, accompanied by a simple test suite:

~~~python
def first_index_sorted(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(a) and a[lo] == x:
        return lo
    return -1


cases = [
    ([], 3, -1),
    ([3], 3, 0),
    ([3], 2, -1),
    ([1, 3, 3, 6, 9, 12], 3, 1),
    ([1, 3, 3, 6, 9, 12], 4, -1),
    ([1, 3, 3, 6, 9, 12], 12, 5),
    ([1, 3, 3, 6, 9, 12], 100, -1),
]

for a, x, expected in cases:
    actual = first_index_sorted(a, x)
    assert actual == expected, (a, x, expected, actual)
~~~

Passing all assertions is good evidence for **the tested cases**, though not a proof of correctness for every array. Reasoning from the invariant, precondition, and strict decrease of `hi - lo` explains why the algorithm generalizes beyond a handful of examples.

In real systems, edge-case bugs can appear at other layers: database rows may not arrive in the assumed order, inputs may use floating-point numbers instead of integers, or fixed-width integers may overflow during addition. Specifications and tests must stay consistent with how data is represented, validated, and passed between program components.

## 9. Self-Practice Exercises

**Exercise 1 — Tracking a Counter.** Given pseudocode that counts how many times adjacent elements decrease:

~~~text
count_drops(A):
    count = 0
    for i = 1, 2, ..., len(A) - 1:
        if A[i] < A[i - 1]:
            count = count + 1
    return count
~~~

Build a table of `i`, `A[i − 1]`, `A[i]`, condition, and `count` after each iteration for A = [5, 4, 4, 1]. Predict the result for A = [] and A = [7]. Why does the loop start at i = 1?

**Exercise 2 — Distinguishing Last Result from First Result.** Consider the pseudocode:

~~~text
find_index(A, x):
    result = -1
    for i = 0, 1, ..., len(A) - 1:
        if A[i] == x:
            result = i
    return result
~~~

With A = [4, 2, 4, 4] and x = 4, record `result` after each iteration. Does the algorithm satisfy the "first position" requirement? Propose the smallest change to satisfy the requirement.

**Exercise 3 — Tracing a Non-Existent Value.** With A = [1, 3, 3, 6, 9, 12], x = 4, trace every `(lo, hi)` pair in `first_index_sorted` and explain why `lo` must not be returned even though it is a valid insertion position.

**Exercise 4 — Fixing an Initialization Bug.** Specification: return the largest element of A; if A is empty, return None. Buggy pseudocode:

~~~text
maximum_bug(A):
    best = 0
    for value in A:
        if value > best:
            best = value
    return best
~~~

Choose the smallest input that exposes the bug. Fix the pseudocode so it works for both empty arrays and all-negative arrays. State an invariant for the fixed version.

### Answer Hints and Verification

**Exercise 1:** The trace table is:

| i | A[i − 1] | A[i] | A[i] < A[i − 1]? | count after iteration |
|---|---:|---:|---|---:|
| Init | — | — | — | 0 |
| 1 | 5 | 4 | True | 1 |
| 2 | 4 | 4 | False | 1 |
| 3 | 4 | 1 | True | **2** |

The result is 2. Both [] and [7] return 0 because no adjacent pair exists. Starting at i = 1 ensures `A[i − 1]` is a valid index.

**Exercise 2:** `result` takes values 0, 0, 2, 3; the final result is **3**, which is the **last** position, violating the first-position requirement of 0. Fix by **returning i immediately when `A[i] == x`** and keeping `return -1` after the loop; the `result` variable is unnecessary. Empty A or absent x still returns −1.

**Exercise 3:** The post-update states are (0, 3), (2, 3), (3, 3). At termination, lo = 3 but A[3] = 6 ≠ 4; it must return **−1**. The value 3 is only the index where 4 could be inserted while preserving ascending order.

**Exercise 4:** A = [−1] already exposes the bug because the code returns 0 while the largest element is −1; A = [] also fails because the specification requires None. One fix:

~~~text
maximum(A):
    if len(A) == 0:
        return None
    best = A[0]
    for i = 1, 2, ..., len(A) - 1:
        if A[i] > best:
            best = A[i]
    return best
~~~

Invariant: after scanning the first k elements (k ≥ 1), `best` is the largest value among those exact k elements. Also test [−5, −2, −8] returning −2 and [7] returning 7.

## 10. Self-Check Table Before Moving from Paper to Code

| Question | Sign It Has Been Checked |
|---|---|
| Is the specification clear? | Exact return values are known for empty data, duplicates, and not found |
| Does it start right? | Accumulators and both bounds are initialized per contract |
| Are accesses safe? | Every `A[i]`, `A[i + 1]`, `A[mid]` has a valid index at the moment of execution |
| Are state updates right? | Table explicitly lists branches and values after each assignment |
| Is loop termination guaranteed? | Stopping condition exists and state makes progress toward it |
| Does it return at the right time? | Does not skip needed elements; does not continue after `return` |
| Have boundaries been tested? | Includes n = 0, 1, 2 and boundaries created by the problem conditions |
| Are expected results independent? | Answers derived from requirements before running the program |

**Habit to keep:** whenever you encounter a new loop, pick a small input, record each state, and ask "what input makes this condition barely true or barely false?". A few rows in a table usually catch indexing bugs, initialization errors, and faulty stopping conditions far earlier than running lots of unguided inputs.
