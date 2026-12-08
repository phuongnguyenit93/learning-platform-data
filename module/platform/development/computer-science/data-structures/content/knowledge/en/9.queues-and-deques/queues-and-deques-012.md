# Monotonic Deque for Sliding Window Extrema

A monitoring system wants the **maximum value across the latest 60 sensor samples** after each new reading. A gradebook wants the **lowest score across every 5 consecutive quizzes**. A latency profiler tracks the **highest latency among the latest k requests**. All three are instances of the **sliding window maximum/minimum** problem.

The straightforward approach rescans all k elements of every window. Given n elements, that can take **O(nk)** time. Yet consecutive windows **overlap heavily**: each step drops one old element and adds one new element. Using a **monotonic deque** storing *candidate indices*, we can compute all maxima or minima across windows of length k in **O(n) time and O(k) auxiliary space**.

This lesson sits in the **Queues and Deques** chapter of **COMPUTER_SCIENCE_DATA_STRUCTURES**. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, studying invariants, operations, and time/space complexity to select appropriate structures. Here, a deque follows a stricter discipline than ordinary FIFO: **maintaining both index order and value monotonicity so the front of the deque is always the extremum candidate**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the exact window of length k at step i, including left/right bounds and when an element expires.
2. Distinguish an ordinary deque from a **monotonic deque**: append at back, pop weaker candidates from back, pop expired items from front.
3. Implement **sliding window maximum** and **sliding window minimum** using `collections.deque` in Python.
4. State and preserve the invariants: **indices increase from front to back**, while **values decrease for max** or **increase for min**.
5. Explain why removing elements less than or equal to the new element is safe in max mode, and state tie-breaking rules for duplicate values.
6. Prove **O(n)** total time via amortized analysis despite `while` loops nested inside `for`.
7. Compare monotonic deques against brute-force scanning, heaps, balanced search trees, and range-query structures.
8. Apply the pattern to streaming inputs, simultaneous min/max, and edge cases properly.

## 2. Formalizing the Sliding Window Problem

Given an array of numbers:

\[
a=[a_0,a_1,\ldots,a_{n-1}]
\]

and a fixed window length `k`, where:

\[
1 \le k \le n.
\]

The j-th window starts at index j and spans **exactly k contiguous elements**:

\[
W_j=[a_j,a_{j+1},\ldots,a_{j+k-1}],
\qquad 0\le j\le n-k.
\]

We want to compute:

\[
M_j=\max(W_j)
\]

or:

\[
m_j=\min(W_j).
\]

There are **n−k+1 complete windows**, so the maximum or minimum output also has **n−k+1 values**.

### 2.1. Standard Example

Given:

~~~text
Index:   0   1   2   3   4   5   6   7
Value:   1   3  -1  -3   5   3   6   7
k = 3
~~~

Windows and maxima:

| Window | Indices | Elements | Maximum |
| --- | --- | --- | ---: |
| 1 | 0..2 | `[1,3,-1]` | 3 |
| 2 | 1..3 | `[3,-1,-3]` | 3 |
| 3 | 2..4 | `[-1,-3,5]` | 5 |
| 4 | 3..5 | `[-3,5,3]` | 5 |
| 5 | 4..6 | `[5,3,6]` | 6 |
| 6 | 5..7 | `[3,6,7]` | 7 |

Results:

~~~python
maxima = [3, 3, 5, 5, 6, 7]
minima = [-1, -3, -3, -3, 3, 3]
~~~

Key insight: between `[1,3,-1]` and `[3,-1,-3]`, only `1` leaves the window and `-3` enters. We should **reuse still-valid extremum candidates** rather than rescanning from scratch.

### 2.2. Window Formula When Scanning to Index i

Right after reading `a[i]`, the latest window holds up to k elements with left boundary:

\[
L(i)=\max(0,i-k+1).
\]

When `i \ge k-1`, the window has all k elements:

\[
[a_{i-k+1},\ldots,a_i].
\]

Thus, before computing the extremum at step i, any index **strictly less than `i-k+1`** is outside the window. We evict them from the front of the deque using the equivalent check:

~~~python
dq[0] <= i - k
~~~

Check the inequality carefully: `i-k` has **expired**, while `i-k+1` remains **valid**. Mixing up `<` and `<=` here causes classic off-by-one bugs.

## 3. Why Does Naive Scanning Cost O(nk)?

A straightforward solution:

~~~python
def sliding_max_naive(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Require 1 <= k <= len(values)")

    result = []

    for left in range(n - k + 1):
        window = values[left:left + k]
        result.append(max(window))

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_max_naive(a, 3) == [3, 3, 5, 5, 6, 7]
~~~

For each of the n−k+1 windows, `max` inspects k elements; Python slicing also allocates a temporary list of size k. Total time:

\[
T(n,k)=\Theta((n-k+1)\cdot k)
\]

for this direct scan. When k is proportional to n, total time hits **O(n²)**. When k is a tiny constant, O(nk) is also O(n), so a simple loop can be preferable for fewer lines and small constant factors.

You can avoid slicing copies with an inner index loop, yet still compare k values per window without changing asymptotic complexity. To improve when k is large or windows are numerous, notice which elements **can never become the maximum** in any future window.

## 4. Intuition: Keep Candidates, Not Every Element

### 4.1. Which Candidates Can Be Discarded Permanently?

Suppose we are scanning and have two elements:

- Older value `a[j]=4` at index j.
- Newer value `a[i]=7` at index i, with `j<i`.

When seeking the **maximum**, 4 can never beat 7 in any future window containing both. Moreover, because 7 sits at a **newer position**, in any fixed-size window sliding right, index j expires **before or at the same time as** index i.

Therefore, once 7 appears, **4 never needs to remain a maximum candidate**. We can pop index j from the **back of the deque** and keep index i.

~~~text
Seen so far:  ... 4 ... 7
Index:            j     i  (j < i)

Finding MAX:
4 is smaller than 7, and older than 7.
While 7 stays in the window, 4 cannot be the max.
Once 7 leaves the window, 4 has already left earlier.
=> Safe to discard candidate 4.
~~~

This reasoning is called **domination**. A larger newer element dominates and eliminates older candidates **not greater than it** at the back of the deque.

For **minimum**, the relation reverses: a **smaller newer** element renders older candidates **not smaller than** it unnecessary.

### 4.2. Why Still Keep Candidates Smaller Than the Current Maximum?

If the deque holds candidate values `[9,7,4]` at increasing indices, 9 is the current maximum. Yet 9 may **expire** on a later step while 7 stays inside the window, making 7 the new maximum.

That is why we store not just **one** current maximum, but a sequence of **candidates not yet dominated by any newer, better element**.

~~~text
deque for MAX (front -> back):
indices: [2, 4, 6]
values:  [9, 7, 4]

Indices increase so the oldest candidate sits at the front.
Values decrease so the front of the deque is the maximum.
~~~

That explains why this structure is both a **deque** (fast removal at both front and back) and **monotonic** (candidate values remain ordered).

## 5. Three Core Operations of a Monotonic Deque

Instead of storing bare values, `dq` stores **array indices**. When processing `a[i]`, execute in order:

1. **Evict expired indices from front**: while `dq[0] <= i-k`, call `popleft()`.
2. **Evict dominated candidates from back**: for max, while `a[dq[-1]] <= a[i]`, call `pop()`.
3. **Append new index at back**: call `append(i)`; once k items have been seen, the maximum is `a[dq[0]]`.

Pseudocode:

~~~text
deque dq = empty
result = []

for i from 0 to n - 1:
    # Step A: drop indices that slid out of the window.
    while dq not empty and dq.front <= i - k:
        dq.pop_front()

    # Step B: drop older candidates no better than a[i].
    while dq not empty and a[dq.back] <= a[i]:
        dq.pop_back()

    # Step C: append position i.
    dq.push_back(i)

    # Step D: emit output only once the window reaches size k.
    if i >= k - 1:
        result.append(a[dq.front])
~~~

**Invariants for max after processing index i:**

- Every index in `dq` lies in the active range \([L(i),i]\).
- Indices in `dq` **increase strictly from front to back**.
- Values `a[index]` in `dq` **decrease strictly from front to back** when using `<=` eviction.
- Every active element in the window **not in `dq`** was dominated by some element with index ≥ its own and value ≥ its own.
- `a[dq[0]]` is the **maximum of the active segment**; when `i >= k-1`, this is the full window's maximum.

Using `<=` removes older equal values because the **newer** equal element stays in the window longer. If you need the **earliest index** when ties occur, use `<` instead of `<=` and allow **non-increasing** values in the deque. We examine this in Section 9.

## 6. Implementing Sliding Window Maximum in Python

~~~python
from collections import deque


def sliding_window_max(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Require 1 <= k <= len(values)")

    dq = deque()  # Stores INDICES, not raw values.
    result = []

    for i, value in enumerate(values):
        # 1. Indices before window start must leave the deque.
        while dq and dq[0] <= i - k:
            dq.popleft()

        # 2. New value dominates trailing values <= it.
        while dq and values[dq[-1]] <= value:
            dq.pop()

        # 3. Append the new element.
        dq.append(i)

        # 4. Emit max only for complete windows.
        if i >= k - 1:
            result.append(values[dq[0]])

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_window_max(a, 3) == [3, 3, 5, 5, 6, 7]

assert sliding_window_max([4, 2, 12, 3, 8], 2) == [
    4, 12, 12, 8
]
assert sliding_window_max([5, 5, 4, 5], 2) == [5, 5, 5]
assert sliding_window_max([-8, -3, -6], 2) == [-3, -3]
assert sliding_window_max([7, 1, 9], 1) == [7, 1, 9]
assert sliding_window_max([7, 1, 9], 3) == [9]
~~~

### 6.1. Why Not Store Values Directly?

If the deque only stored `[5,5,3]`, how would you know **which 5** left the window? Duplicate values hide positions. Moreover, expiration checks require comparing the index against the left boundary.

Storing **indices** solves everything at once:

- `dq[0] <= i-k`: tells whether an element is too old.
- `values[dq[-1]] <= value`: compares trailing candidate against the new value.
- `values[dq[0]]`: retrieves the current maximum.
- Easily returns the **maximum's index** if requirements ask for it.

In streaming inputs where the full array isn't retained, store **`(index, value)`** pairs instead of bare indices. For huge streams of n samples, this avoids retaining full history while keeping deque state in O(k) memory.

### 6.2. Why Check `i >= k-1`?

Before seeing k elements, there is no complete window of length k. For k=3:

~~~text
i=0: seen [1]        -> do not emit yet
i=1: seen [1,3]      -> do not emit yet
i=2: seen [1,3,-1]   -> emit max = 3
~~~

Emitting from i=0 would return extrema for **incomplete prefix windows**, violating the stated contract. A streaming API may intentionally emit running prefix extrema, in which case that differing contract must be documented explicitly.

### 6.3. Valid Conditions for k

Above, the precondition is `1 <= k <= n`. Thus:

- `k = 1`: each window has one element; output equals input.
- `k = n`: single window; output is the global maximum.
- `k = 0` or `k < 0`: no valid positive-length window; raises `ValueError`.
- `k > n`: no complete window exists; raises `ValueError`.
- `n = 0`: no k satisfies `1 <= k <= n`, so also raises `ValueError`.

Some APIs choose to return `[]` for invalid k; what matters is adopting a **consistent, documented rule** rather than letting edge cases fail with random index errors.

## 7. Step-by-Step Algorithm Trace

With `a=[1,3,-1,-3,5,3,6,7]`, `k=3`, scan left to right. The table shows **deque state after evicting expired items, popping dominated items, and appending the new index**.

| i | a[i] | Active left bound | Index deque after step | Corresponding values | Emitted max |
| ---: | ---: | ---: | --- | --- | ---: |
| 0 | 1 | 0 | `[0]` | `[1]` | — |
| 1 | 3 | 0 | `[1]` | `[3]` | — |
| 2 | −1 | 0 | `[1,2]` | `[3,-1]` | 3 |
| 3 | −3 | 1 | `[1,2,3]` | `[3,-1,-3]` | 3 |
| 4 | 5 | 2 | `[4]` | `[5]` | 5 |
| 5 | 3 | 3 | `[4,5]` | `[5,3]` | 5 |
| 6 | 6 | 4 | `[6]` | `[6]` | 6 |
| 7 | 7 | 5 | `[7]` | `[7]` | 7 |

### 7.1. Explaining Three Key Moments

**i = 1:** element 3 is newer and larger than 1. Index 0 is popped from the **back of the deque**, then index 1 is appended. Index 0 is unneeded because in every future window holding both 1 and 3, 3 wins; when 3 expires, 1 has already expired.

**i = 3:** left bound is 1, so index 1 remains valid. Candidate values `[3,-1,-3]` decrease monotonically; the front is index 1, so max of `[3,-1,-3]` is 3.

**i = 4:** left bound is 2, so index 1 expires and is popped from the **front of the deque**. New value 5 exceeds both −3 and −1, popping them from the **back of the deque**. Only index 4 with value 5 remains.

**Do not misread the table:** at i=4, −1 and −3 still sit inside window `[-1,-3,5]`; they merely **stopped being maximum candidates**. The deque need not hold k items, so never infer window size from deque length.

## 8. Proof of Correctness via Invariants

To use monotonic deques reliably, understand why discarding candidates never loses future extrema.

### 8.1. Evicting Expired Items from the Front Is Safe

At step i, valid indices lie in \([L(i),i]\) where `L(i)=max(0,i-k+1)`. Any index j < L(i) is outside the current window and **can never re-enter** any future window because the left boundary only advances right.

Since the deque stores indices in increasing order, the oldest index always sits at the **front**. Thus `popleft` until the front is valid suffices; scanning the middle of the deque is unnecessary.

### 8.2. Evicting Smaller Candidates from the Back Is Safe

Suppose the deque holds index j at the back and we are adding index i with `i>j`. If:

\[
a_j \le a_i,
\]

then for any current or future window containing j, that window also contains i **once i has been processed and the fixed-length-k window slides right**. Reason: i arrived after j and will expire later than j.

Thus j can never win as maximum over i; dropping j **never loses the true maximum**. Looping from the back removes all indices dominated by i.

### 8.3. Why Is the Front Element the Maximum?

After evicting expired and dominated indices, the deque holds valid indices with **strictly decreasing** values (under `<=`). Thus the front value is the largest **among remaining candidates**.

Any valid index previously removed from the deque was dominated by a newer element with value at least as large; if that element was later removed, the domination chain leads to a surviving candidate with value at least as large. Hence no removed valid element can exceed the value at the front of the deque.

Therefore:

\[
a_{\mathrm{dq.front}}=\max(a_{L(i)},\ldots,a_i).
\]

When `i >= k-1`, this is the exact maximum of the complete window.

### 8.4. Guaranteeing Each Index Enters Once

After popping from the back, we append i. All remaining indices are strictly less than i, preserving increasing index order. Because an index is appended **only when first scanned**, it never appears twice in the deque.

The structure **drops non-candidate elements**, yet retains sufficient candidates to report exact extrema at all times.

## 9. Equal Elements: Use `<=` or `<`?

When **only the maximum value** is required, both rules produce identical outputs:

- `while values[dq[-1]] <= value: dq.pop()`: drops older **equal** candidates too, keeping the **newest** occurrence among ties. Candidate values are **strictly decreasing**.
- `while values[dq[-1]] < value: dq.pop()`: drops only **strictly smaller** candidates, retaining ties. Candidate values are **non-increasing**.

Example `values=[5,5,5]`, `k=2`:

~~~text
Using <=, after i=1: deque [1]       (keeps newest 5)
Using  <, after i=1: deque [0,1]     (keeps both 5s)
Both return max = 5.
~~~

**If the problem also asks for the index of the maximum:**

- To get the **latest index** among equal maxima, `<=` is appropriate.
- To get the **earliest valid index in the window**, retain equal candidates using `<`. The front of the deque picks the oldest valid tie.

Example returning `(index, value)` for the **earliest maximum index on ties**:

~~~python
from collections import deque


def sliding_max_earliest_index(values, k):
    if not 1 <= k <= len(values):
        raise ValueError("Invalid window size")

    dq = deque()
    output = []

    for i, value in enumerate(values):
        while dq and dq[0] <= i - k:
            dq.popleft()

        # Evict only strictly smaller candidates; retain equal values.
        while dq and values[dq[-1]] < value:
            dq.pop()

        dq.append(i)

        if i >= k - 1:
            index = dq[0]
            output.append((index, values[index]))

    return output


assert sliding_max_earliest_index([5, 5, 4, 5], 2) == [
    (0, 5), (1, 5), (3, 5)
]
~~~

Check each window: `[5,5]` selects index 0; `[5,4]` selects 1; `[4,5]` selects 3. When only **values** are needed, dropping ties usually keeps the deque shorter without altering results.

**Note:** if data contains values lacking a consistent total order, such as floating-point `NaN`, `<=`/`>=` invariants may break desired max/min semantics. Define how special values are handled before running the algorithm.

## 10. Switching to a Monotonic Deque for Minimum

Max and min structures are **symmetric**. When seeking **min**, a **smaller or equal** newer value dominates older candidates **greater than or equal** to it.

Change only the back-eviction condition:

~~~text
MAX: while a[dq.back] <= a[i]: pop_back()
MIN: while a[dq.back] >= a[i]: pop_back()
~~~

For `MIN`, values in the deque increase strictly from front to back when using `>=`. The front of the deque is the **smallest** valid element.

### 10.1. Python Implementation

~~~python
from collections import deque


def sliding_window_min(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Require 1 <= k <= len(values)")

    dq = deque()
    result = []

    for i, value in enumerate(values):
        while dq and dq[0] <= i - k:
            dq.popleft()

        # Symmetric to max: pop candidates >= new value.
        while dq and values[dq[-1]] >= value:
            dq.pop()

        dq.append(i)

        if i >= k - 1:
            result.append(values[dq[0]])

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]

assert sliding_window_min(a, 3) == [-1, -3, -3, -3, 3, 3]
assert sliding_window_min([4, 2, 12, 3, 8], 2) == [2, 2, 3, 3]
assert sliding_window_min([7, 1, 9], 1) == [7, 1, 9]
assert sliding_window_min([7, 1, 9], 3) == [1]
~~~

Complexity remains **O(n) time and O(k) auxiliary space** for fixed k and O(1) double-ended deque operations.

### 10.2. Computing Both Max and Min in One Pass

We can maintain **two parallel deques**:

- `maxdq`: values decreasing by index.
- `mindq`: values increasing by index.

~~~python
from collections import deque


def sliding_min_max(values, k):
    if not 1 <= k <= len(values):
        raise ValueError("Require 1 <= k <= len(values)")

    maxdq = deque()
    mindq = deque()
    result = []

    for i, value in enumerate(values):
        while maxdq and maxdq[0] <= i - k:
            maxdq.popleft()
        while mindq and mindq[0] <= i - k:
            mindq.popleft()

        while maxdq and values[maxdq[-1]] <= value:
            maxdq.pop()
        while mindq and values[mindq[-1]] >= value:
            mindq.pop()

        maxdq.append(i)
        mindq.append(i)

        if i >= k - 1:
            result.append((
                values[mindq[0]],
                values[maxdq[0]],
            ))

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_min_max(a, 3) == [
    (-1, 3),
    (-3, 3),
    (-3, 5),
    (-3, 5),
    (3, 6),
    (3, 7),
]
~~~

Using two deques does not raise complexity from O(n) to O(n²): each index enters each deque once and leaves each deque at most once.

## 11. Proving O(n): Amortized Analysis

The loop structure is:

~~~python
for i in range(n):
    while dq and ...:
        dq.popleft()
    while dq and ...:
        dq.pop()
    dq.append(i)
~~~

At first glance, two `while` loops nested inside `for` can mislead people into guessing **O(n²)**. The right way to count is tracking **total insertions and deletions** across the entire run:

1. Each index `i` is **appended exactly once**.
2. An index leaving the deque via `popleft` or `pop` **never re-enters**.
3. Thus, across all n iterations, total removals from both ends **cannot exceed n**.
4. The remaining steps in each `for` iteration perform constant checks and index reads.

Hence:

\[
\begin{aligned}
\text{Total appends} &\le n,\\
\text{Total pop + popleft} &\le n,\\
\text{Total time} &= O(n).
\end{aligned}
\]

This is **amortized analysis**: one iteration may pop many candidates, yet each candidate can only be popped **once in its entire lifetime**.

### 11.1. Even Heavy-Pop Examples Stay Linear

Consider a **strictly increasing** sequence:

~~~text
a = [1, 2, 3, 4, 5, 6]
k = 4
~~~

Each new item pops the immediately preceding candidate so the deque usually holds one index: n appends and n−1 pops, still **O(n)**.

Another scenario: the deque accumulates many decreasing candidates `[9,8,7,6,5]`, then `10` arrives. That single iteration pops **five** candidates, yet none of those five can be popped a second time elsewhere. Counting pops **per element**, rather than multiplying "worst single step × n," yields the tight bound.

### 11.2. Why Is Auxiliary Space O(k)?

At every point after evicting expired indices, all indices in the deque belong to the latest window of length **at most k**. Each index appears at most once, so:

\[
|\mathrm{dq}|\le k.
\]

The deque holds at most k **indices**, taking O(k) auxiliary space. Storing outputs for all `n-k+1` windows adds O(n−k+1) space. Thus:

- **Excluding output:** O(k) algorithm state memory.
- **Including output:** O(k+n−k+1) = O(n) when materializing all results.
- **Streaming and emitting immediately:** maintains O(k) state without retaining the full array or result list.

### 11.3. When Can O(n) Fail to Model Actual Cost?

The analysis assumes:

- Accessing `values[i]` and comparing two values take O(1).
- `append`, `pop`, and `popleft` on the deque cost O(1) under the API used.
- Index values fit standard machine arithmetic.
- Underlying elements are not mutated behind the scenes so values at stored indices change.

If object comparison is expensive or indexing triggers I/O, add those costs. Big-O in element count alone does not predict memory/disk stalls or heavy comparators.

## 12. Streaming Variant: Without Storing the Whole Array

When samples arrive one by one and total n is unknown upfront, store **`(index, value)`** pairs inside the deque. All state needed to compute the max of the latest k samples resides inside the deque without keeping all past inputs.

~~~python
from collections import deque


class StreamingWindowMax:
    def __init__(self, k):
        if not isinstance(k, int) or k <= 0:
            raise ValueError("k must be a positive integer")

        self.k = k
        self.next_index = 0
        self.dq = deque()  # (index, value) from oldest to newest.

    def push(self, value):
        i = self.next_index
        self.next_index += 1

        # Evict candidates outside the latest k samples.
        while self.dq and self.dq[0][0] <= i - self.k:
            self.dq.popleft()

        # Older candidates <= new value are no longer needed.
        while self.dq and self.dq[-1][1] <= value:
            self.dq.pop()

        self.dq.append((i, value))

        # Not enough samples yet for a complete window.
        if i < self.k - 1:
            return None

        return self.dq[0][1]


stream = StreamingWindowMax(3)

assert [
    stream.push(value)
    for value in [1, 3, -1, -3, 5, 3, 6, 7]
] == [None, None, 3, 3, 5, 5, 6, 7]
~~~

**Contract of this example:** inputs are numbers with a consistent comparison order; `None` signals "fewer than k samples seen," so do not pass `None` as a valid sample value. Each `push` does **at most one rear append** and potentially multiple removals from either end, totaling O(n) across n samples.

A production stream processor can emit output events to downstream consumers as soon as the window reaches k items, avoiding keeping full history. If historical samples must still be retained for other queries, manage that in a **separate structure** alongside the candidate deque.

### 12.1. Time-Based Windows Differ from Count-Based Windows

The example above tracks the **latest k samples**, not the **latest 60 seconds**. When arrivals are irregular, a time-based window expires by timestamp:

~~~text
Pop front of deque while candidate's timestamp < t_current - Δ
~~~

Define clearly whether the boundary is inclusive or exclusive, arrival ordering, and late-arriving samples. If sample timestamps are **non-decreasing** in processing order, the left boundary moves monotonically forward and the same pruning logic holds. If samples arrive **out of timestamp order** and backfill past times, a one-way deque cannot solve it alone; sort, buffer events, or use a range-query structure.

## 13. Edge Cases and Challenging Conditions

### 13.1. Strictly Decreasing Data

If `a=[9,8,7,6,5]` and k=3, new values are always smaller than older candidates, so the deque holds up to k indices:

~~~text
Window [9,8,7] -> deque values [9,8,7] -> max=9
Window [8,7,6] -> pop 9 from front     -> max=8
Window [7,6,5] -> pop 8 from front     -> max=7
~~~

When no new candidate dominates older ones, keeping multiple candidates lets the algorithm **fall back to the next maximum** once the largest expires.

### 13.2. Strictly Increasing Data

If `a=[1,2,3,4,5]`, k=3, each new value pops smaller trailing candidates:

~~~text
Window [1,2,3] -> max 3
Window [2,3,4] -> max 4
Window [3,4,5] -> max 5
~~~

The deque typically holds one item, and total pops stay O(n).

### 13.3. All Equal Values

If `a=[5,5,5,5]`, k=3, every max and min equals 5. With `<=` for max and `>=` for min, the deque holds only the newest index among ties. With strict `<`/`>`, it retains multiple equal indices, still bounded by k and still O(n).

### 13.4. Arrays with Negative Numbers

The deque relies purely on **relative comparisons**, not sign. For instance `[-10,-4,-7]` with k=2 has maxima `[-4,-4]` and minima `[-10,-7]`. Initializing a running max to `0` fails on all-negative inputs; pulling real data via the deque avoids that bug.

### 13.5. Input Mutated Mid-Scan

Because we store indices and compare via `values[dq[-1]]`, if another thread or routine **modifies an already-processed element** in the array, prior monotonicity invariants break. The algorithm assumes **already-scanned values stay immutable** while processing that window sequence.

If arbitrary point updates and range-extremum queries are required, consider a **segment tree** or balanced ordered structure instead of misusing a monotonic deque as a general dynamic index.

### 13.6. Changing k Over Time

This technique relies on the left boundary **advancing monotonically right**. If `k` suddenly grows so the window **expands backward to the left**, previously evicted candidates may be needed again, yet the deque no longer has them.

Hence you cannot arbitrarily mutate `k` and expect valid results from the existing deque. If `k` varies such that left bound `L` never decreases and right bound `R` only increases, you can adjust the expiration check against `L`. For arbitrary range queries, choose a suitable data structure.

## 14. Comparison with Heaps, Trees, and Range Queries

No single structure fits every query pattern. This problem's signature is **each window shifts by one position with monotonic boundaries**. That is what a monotonic deque exploits.

| Approach | Total time for all windows | Typical auxiliary space | When appropriate |
| --- | --- | --- | --- |
| Scan k elements per window | **O((n-k+1)k)** | O(1) without slicing copies | Tiny k, simple scripts, few windows |
| Monotonic deque | **O(n)** | **O(k)** | One-directional sliding window max/min |
| Max-heap of `(-value,index)` with lazy deletion | **O(n log n)** simple upper bound | Can reach **O(n)** if stale items sit deep in heap | Need priority flexibility or existing heap machinery |
| Multiset / balanced BST holding exact window items | **O(n log k)** | **O(k)** | Need rank/order queries, min/max, arbitrary element removal |
| Segment tree over fixed array | Build **O(n)**, query **O(log n)** | **O(n)** | Arbitrary non-sliding query ranges with point updates |
| Sparse table for static min/max | Preprocess **O(n log n)**, query **O(1)** | **O(n log n)** | Many arbitrary static range queries without updates |

**Note on heaps:** standard heaps don't support O(log k) deletion by arbitrary index, so solutions often use **lazy deletion**: push `(value,index)` pairs and discard stale items only when they reach the top. The heap can accumulate stale entries underneath and grow to O(n) size despite window length k. Achieving O(k) space and O(n log k) time requires indexed deletion or a structure supporting delete; do not assume `heapq` gives those bounds automatically.

**Heaps/priority queues** and **monotonic deques** both find extrema, yet heaps serve general priority selection while monotonic deques exploit **sequential window boundaries**. Hash tables handle key lookup; balanced trees handle order and updates; graphs capture edge relations. That is why structure selection follows **dominant operations and invariants**.

## 15. Real-World Applications

### 15.1. Sensor Monitoring

Given one reading per second and window k=60, find the **peak temperature across the latest 60 readings**. A max monotonic deque emits one maximum per new sample after warming up, running linearly in sample count with O(60) state instead of rescanning 60 items every second.

If sensor readings arrive **irregularly**, k=60 samples is not 60 seconds. Decide explicitly between sample-count windows and timestamp windows.

### 15.2. Maximum Latency Alerting

A service records `latency_ms` measurements. Given a 250 ms threshold and needing an alert whenever **max latency over the last k requests exceeds the threshold**:

1. Push each new measurement into a max monotonic deque tracker.
2. Read the maximum once k samples exist.
3. Compare against 250.
4. Emit an alert event if exceeded.

The deque lowers computation cost; it does not replace system policies like sample-loss handling, load shedding, alert deduplication, or rate limiting.

### 15.3. Window Range (Amplitude)

When you need **max − min** per window, maintain two deques as in Section 10:

~~~python
a = [4, 2, 12, 3, 8]
k = 2

pairs = sliding_min_max(a, k)
ranges = [maximum - minimum for minimum, maximum in pairs]

assert pairs == [(2, 4), (2, 12), (3, 12), (3, 8)]
assert ranges == [2, 10, 9, 5]
~~~

This measures temperature swing, signal amplitude, or local stability across consecutive segments. If averages or sums are also required, maintain a separate **sliding window sum**; a deque does not compute sums in O(1) by itself.

### 15.4. Windows Over a Bit Stream

For a sequence of 0/1 bits, the window max is 1 iff at least one 1-bit exists, and min is 0 iff at least one 0-bit exists. A monotonic deque still works, yet counting 1-bits in the window is far simpler for Boolean extrema. Match the structure to the **value domain** and **target metric**, not merely the phrase "sliding window."

## 16. Common Implementation Bugs and Fixes

**Bug 1 — Storing values instead of indices.** Cannot tell which duplicate expired. Store indices or `(index,value)` pairs.

**Bug 2 — Evicting expired items with `dq[0] < i-k`.** Index `i-k` is already outside `[i-k+1,i]`. Use `dq[0] <= i-k` or `dq[0] < i-k+1`.

**Bug 3 — Using max eviction condition for min.** Max pops from back when `old <= new`; min pops when `old >= new`.

**Bug 4 — Popping dominated items from the front.** New items only dominate candidates **at the back** until monotonicity is restored. The front holds the oldest candidate and may be the active extremum.

**Bug 5 — Emitting output starting at i=0 when k>1.** The window hasn't reached k items yet. Emit only when `i>=k-1`, unless prefix windows are explicitly specified.

**Bug 6 — Assuming the deque always holds k elements.** It holds only **non-dominated candidates**; count ranges from 1 to k on non-empty inputs.

**Bug 7 — Counting nested `while` loops and concluding O(n²).** Each index enters once and leaves once; total pops are O(n).

**Bug 8 — Omitting tie-breaking policy.** `<=` keeps the newest tie; `<` keeps ties to return the earliest index. If only the **extremum value** is needed, both are correct.

**Bug 9 — Forgetting bounds on k.** For k=0, k>n, or empty arrays, full windows are undefined; validate preconditions explicitly.

**Bug 10 — Reusing a deque after expanding the window leftward.** Previously evicted candidates cannot be recovered. Use this approach only when the left bound never moves backward.

**Bug 11 — Holding indices into an array being inserted into, deleted from, or reordered.** Indices change meaning. The algorithm assumes an immutable scanned prefix, or an append-only stream.

**Bug 12 — Mistaking a monotonic deque for an arbitrary sorted list.** It maintains **time/index** ordering and does not support middle insertions or arbitrary subrange extremum queries on demand.

## 17. Practice Exercises and Solutions

### Exercise 1. Hand Tracing

Given `a=[4,2,12,3,8]`, `k=2`. List the maximum and minimum of every complete window.

**Answer:**

~~~text
[4, 2]  -> max 4,  min 2
[2,12]  -> max 12, min 2
[12,3]  -> max 12, min 3
[3, 8]  -> max 8,  min 3

Max = [4, 12, 12, 8]
Min = [2, 2, 3, 3]
~~~

### Exercise 2. Tracing the Max Deque

Given `a=[9,7,8,6]`, `k=3` with `<=` eviction. After processing `i=2`, which **indices** are in the deque? After `i=3`, what is in the deque and what is the maximum?

**Answer hint:** i=0 → `[0]`; i=1 → `[0,1]`; i=2 has value 8 so pops index 1 (value 7), leaving `[0,2]` (values `[9,8]`). At i=3, left bound is 1 so index 0 expires; append index 3 (value 6), leaving `[2,3]` with values `[8,6]`, max = 8.

### Exercise 3. Why Drop Smaller Older Values?

In max mode, given `a[3]=5` and `a[6]=8`; at i=6, why can index 3 be popped when 8 arrives?

**Answer:** 8 is both larger and newer than 5. Any future window holding both picks 8, and 5 expires before 8. Thus 5 can never become the maximum of any window once 8 appears.

### Exercise 4. Expired Indices

With k=4 and currently at i=9, which indices form the complete window? Is index 5 still valid in the deque?

**Answer:** the window is indices `[6,7,8,9]`; index 5 has expired since `5 <= 9-4`. Evict it from the front if present.

### Exercise 5. Duplicate Values and argmax Position

Given `a=[5,5,4,5]`, k=2. If asked for the **earliest maximum index in each window**, use `<=` or `<` when popping from the back?

**Answer:** use `<`, retaining **equal** candidates. The earliest max indices across the three windows are `[0,1,3]`; all max values equal 5.

### Exercise 6. Proving Linear Time

With n items and two `while` loops inside `for`, can an index be popped via `pop` and `popleft` **multiple times**? Deduce total removals.

**Answer:** no. Each index is appended once and never reinserted after leaving. It can be removed at most once by either end. Total removals across the whole run **never exceed n**, giving O(n) total time.

### Exercise 7. Boundary Cases k=1 and k=n

Given `a=[-2,5,1]`. Compute max results for k=1 and k=3.

**Answer:** k=1 → `[-2,5,1]`; k=3 → `[5]`. Both are key boundary tests.

### Exercise 8. Streaming the Latest k Samples

`StreamingWindowMax(3)` receives `[2,1,4,3]`. What does `push` return on each of the four calls?

**Answer:** `[None,None,4,4]`. The first two calls lack a full three-sample window; windows `[2,1,4]` and `[1,4,3]` both have maximum 4.

### Exercise 9. Changing Window Length

After evicting all indices before i−k+1, if k suddenly doubles so the window **expands leftward**, can the current deque still compute accurate answers?

**Answer:** no. Older candidates evicted under the earlier left boundary cannot be reconstructed from the deque alone. You must rebuild from historical data or use a structure supporting arbitrary ranges.

### Exercise 10. Finding Range Amplitude

Given `a=[4,2,12,3,8]`, k=2. Compute `max-min` per window and explain how to do it in O(n).

**Answer:** `[2,10,9,5]`. Maintain one max deque and one min deque simultaneously; each element enters and leaves each deque at most once, giving O(n) total time and O(k) state.

## 18. Summary

A **monotonic deque** optimizes extremum queries over **ordered sliding windows**, going beyond an ordinary deque:

- For **max**, store indices in ascending order with candidate values **strictly decreasing**. Pop expired indices from front, pop older values `<=` new value from back, append new index, and read `a[dq[0]]`.
- For **min**, flip the back-eviction check to `>=`, keeping candidate values **increasing**.
- **Correctness** rests on two facts: old indices leave the window permanently, and newer better elements dominate older ones because they also expire later.
- **O(n) time** holds because each index enters and leaves the deque at most once; **O(k) auxiliary space** holds because only active-window candidates are kept.
- When both max and min are needed, **two deques** remain O(n). For streaming data, store `(index,value)` pairs and emit starting at sample k.

This technique excels when **the right bound advances, the left bound never retreats, values are totally ordered, and scanned values stay immutable**. If arbitrary updates, random range queries, or backward-expanding windows are needed, consider indexed heaps, balanced trees, or range-query structures. Right choices always begin with **data invariants and target operations**, never just a structure's name.
