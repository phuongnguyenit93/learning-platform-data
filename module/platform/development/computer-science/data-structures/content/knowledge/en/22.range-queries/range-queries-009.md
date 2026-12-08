# Range Queries, Cumulative Sum Search, and Necessary Conditions

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Range Queries

## Learning Objectives

After this lesson, you will be able to:

1. Represent cumulative sums using a prefix sum array.
2. Compute the sum over a range using the difference of two prefix sums.
3. Distinguish element indices from boundary indices of a half-open range.
4. Find the first position where the cumulative sum reaches or exceeds a threshold using binary search when monotonicity holds.
5. State the necessary conditions for a query to have a solution and for binary search to be valid.
6. Explain why negative numbers break the monotonicity of prefix sums.
7. Use a hash map to count subarrays with sum K when sums can be negative.
8. Choose among prefix sums, Fenwick trees, and segment trees based on query and update patterns.

## 1. The Range Query Problem

Given a numeric array:

~~~text
A = [3, 1, 4, 2, 5]
~~~

A range query might ask:

- What is the sum of elements from position l to r?
- At which position does the cumulative sum reach threshold X?
- Is there a subarray with sum equal to K?
- How many subarrays have sum equal to K?

If every sum query has to re-add every element, one query can cost O(n). For q queries on a static array, the direct approach can cost O(qn).

We can preprocess **prefix sums** to answer range sums in O(1). When elements are non-negative, prefix sums are also monotonic, allowing binary search to locate threshold positions.

Keep in mind: every technique has its own applicability conditions. Prefix sums still compute sums accurately when negative numbers are present, but binary search on prefix sums is valid only when the prefix sum sequence is monotonic.

## 2. Index Convention: Using Half-Open Ranges [l, r)

In this lesson, range [l, r) includes the elements:

~~~text
A[l], A[l+1], ..., A[r-1]
~~~

The left endpoint l is included; the right endpoint r is excluded.

For an array with n elements:

- Valid element indices: 0 through n-1.
- Valid boundary indices: 0 through n.
- Full-array range is [0, n).
- Empty range at position k is [k, k).

Example:

~~~text
A = [3, 1, 4, 2, 5]
     0  1  2  3  4

[1, 4) = [1, 4, 2]
~~~

The length of range [l, r) is r-l. This convention keeps the range sum formula concise and handles empty ranges naturally.

## 3. Prefix Sums

Define an array P with n+1 elements:

~~~text
P[0] = 0
P[k+1] = P[k] + A[k], for 0 <= k < n
~~~

Equivalently:

~~~text
P[k] = A[0] + A[1] + ... + A[k-1]
~~~

P[k] is the sum of the first k elements. P[0] is the sum of an empty range, equal to 0.

With:

~~~text
A = [3, 1, 4, 2, 5]
~~~

We get:

~~~text
index: 0  1  2  3  4  5
P:     0  3  4  8 10 15
~~~

### 3.1. Why Does Array P Have n+1 Elements?

Array A has n elements, which create n+1 boundaries:

~~~text
| A[0] | A[1] | A[2] | ... | A[n-1] |
0      1      2      3          n
~~~

P[k] stores the sum before boundary k. As a result, the sum of [l, r) is the difference between P[r] and P[l], even when l = 0.

### 3.2. Building Prefix Sums

~~~python
def build_prefix_sum(values):
    prefix = [0] * (len(values) + 1)

    for i, value in enumerate(values):
        prefix[i + 1] = prefix[i] + value

    return prefix


values = [3, 1, 4, 2, 5]
prefix = build_prefix_sum(values)
assert prefix == [0, 3, 4, 8, 10, 15]
~~~

Preprocessing time O(n), memory O(n).

## 4. Range Sum Queries Using Two Prefix Sums

The sum of range [l, r) is:

~~~text
sum(A[l:r]) = P[r] - P[l]
~~~

Reason: P[r] holds the sum A[0] through A[r-1], while P[l] holds A[0] through A[l-1]. Subtracting eliminates the shared part before l, leaving A[l] through A[r-1].

Example:

~~~text
A      = [3, 1, 4, 2, 5]
P      = [0, 3, 4, 8, 10, 15]

sum([1, 4)) = P[4] - P[1]
            = 10 - 3
            = 7
~~~

### 4.1. Implementation

~~~python
def range_sum(prefix, left, right):
    n = len(prefix) - 1
    if not (0 <= left <= right <= n):
        raise IndexError("invalid half-open range")

    return prefix[right] - prefix[left]


assert range_sum(prefix, 1, 4) == 7
assert range_sum(prefix, 0, 5) == 15
assert range_sum(prefix, 2, 2) == 0
~~~

Each query requires two array reads and one subtraction: O(1).

### 4.2. If the Problem Uses Closed Ranges [l, r]

Some problem statements index ranges inclusively at both endpoints. Then:

~~~text
sum(A[l:r+1]) = P[r+1] - P[l]
~~~

Do not take P[r] because element A[r] would be omitted. When converting from closed to half-open, replace [l, r] with [l, r+1).

### 4.3. Range Sums Can Be Negative

Prefix sums do not require non-negative elements. For example:

~~~text
A = [4, -7, 3, 2]
P = [0, 4, -3, 0, 2]
~~~

The formula P[r]-P[l] still holds. The correctness of prefix sums stems from addition and subtraction, regardless of element signs.

## 5. Validity Conditions for a Range Query

Before computing, check that the range lies within the index domain:

~~~text
0 <= l <= r <= n
~~~

This is the necessary condition for a valid half-open range in an array of length n.

Cases:

| Condition | Meaning |
| --- | --- |
| l < 0 | Left boundary is outside the array |
| r > n | Right boundary exceeds the end boundary |
| l > r | Boundaries are in invalid order |
| l = r | Empty range, sum equals 0 |
| l = 0, r = n | Entire array |

In production APIs, choose an explicit way to handle invalid indices: raise an error, return an error result, or require caller validation. Do not silently clamp indices into the valid range, because that can mask bugs.

## 6. Cumulative Sums and Monotonicity

We want to find the smallest boundary k such that:

~~~text
P[k] >= X
~~~

This is the problem of finding **the first position where the cumulative sum reaches threshold X**.

If every element A[i] is non-negative:

~~~text
A[i] >= 0
~~~

then:

~~~text
P[i+1] = P[i] + A[i] >= P[i]
~~~

Hence P is **non-decreasing** (monotone non-decreasing).

Example:

~~~text
A = [2, 0, 3, 1]
P = [0, 2, 2, 5, 6]
~~~

Values may repeat when A[i] = 0, but never decrease. We can use lower_bound to find the first position with P[k] >= X.

### 6.1. Non-Decreasing vs. Strictly Increasing

- If A[i] >= 0, P is non-decreasing.
- If A[i] > 0 for all i, P is strictly increasing.

Binary search lower_bound only requires non-decreasing order; values do not all have to be distinct.

### 6.2. Why Do Negative Numbers Break This Condition?

If A[i] can be negative, P can decrease:

~~~text
A = [5, -8, 6]
P = [0, 5, -3, 3]
~~~

With X = 4, condition P[k] >= 4 is true at k = 1 and then false at k = 2. The prefix sum can drop back below the threshold after having exceeded it.

An even clearer counterexample:

~~~text
A = [5, -2, 4]
P = [0, 5, 3, 7]
X = 4
~~~

The true/false pattern of P[k] >= 4 is:

~~~text
k:          0  1  2  3
P[k]:       0  5  3  7
reaches X?: F  T  F  T
~~~

The predicate no longer consists of a False block followed by a True block. Binary search cannot rely on such a non-monotonic predicate.

## 7. Finding the First Position Where Cumulative Sum Reaches a Threshold

When P is non-decreasing, use binary search for lower_bound:

~~~python
def first_prefix_at_least(prefix, target):
    """Return smallest k such that prefix[k] >= target; None if none exists.

    Precondition: prefix is non-decreasing (e.g., all original elements non-negative).
    """
    n = len(prefix) - 1
    if target <= prefix[0]:
        return 0
    if target > prefix[n]:
        return None

    left, right = 0, n + 1
    while left < right:
        mid = (left + right) // 2
        if prefix[mid] >= target:
            right = mid
        else:
            left = mid + 1

    return left
~~~

Example:

~~~python
values = [2, 0, 3, 1]
prefix = build_prefix_sum(values)

assert prefix == [0, 2, 2, 5, 6]
assert first_prefix_at_least(prefix, 1) == 1
assert first_prefix_at_least(prefix, 2) == 1
assert first_prefix_at_least(prefix, 3) == 3
assert first_prefix_at_least(prefix, 6) == 4
assert first_prefix_at_least(prefix, 7) is None
assert first_prefix_equal(prefix, 2) == 1
assert first_prefix_equal(prefix, 4) is None
~~~

Note: the function returns a **boundary index k**, not an element index. If you want the first element whose addition brings the cumulative sum to the threshold, that element index is k-1 (when k > 0).

### 7.1. Binary Search Invariant

Throughout the loop, we maintain:

- Every position strictly before left has P[k] < target.
- Every position from right onward has P[k] >= target.

At each step:

- If P[mid] >= target, the answer cannot lie to the right of mid; narrow right = mid.
- If P[mid] < target, mid cannot be the answer; advance left = mid + 1.

When left = right, that is the first position satisfying the condition.

### 7.2. Necessary Conditions for a Result

With P[0] = 0 and A[i] >= 0:

- If target <= 0, the smallest valid boundary is 0.
- If target > P[n], no boundary satisfies the condition.
- If 0 < target <= P[n], there definitely exists a boundary k in [1, n] with P[k] >= target because P is non-decreasing and P[n] reaches the threshold.

These are the necessary and sufficient conditions for "at least target" in this model.

If the question is "cumulative sum equals target exactly," the condition 0 <= target <= P[n] is only necessary, not sufficient. For example, P = [0, 2, 2, 5] and target = 4 lies in [0, 5] yet never appears in P.

### 7.3. Finding Cumulative Sum Exactly Equal to X

Find lower_bound first, then verify equality:

~~~python
def first_prefix_equal(prefix, target):
    index = first_prefix_at_least(prefix, target)
    if index is None:
        return None
    if prefix[index] != target:
        return None
    return index
~~~

For a non-decreasing sequence, if target exists then lower_bound returns its first occurrence. When zeros are present, prefix sum values may repeat; lower_bound still selects the first occurrence.

## 8. From Prefix Boundary to Element Index

Suppose A is a non-negative frequency array:

~~~text
A = [2, 0, 3, 1]
P = [0, 2, 2, 5, 6]
~~~

We want the first element where adding left to right reaches a sum of at least 4.

lower_bound returns k = 3 because P[3] = 5 is the first value reaching threshold 4. The element just added is:

~~~text
index = k - 1 = 2
A[index] = 3
~~~

If using 1-based indexing, the element position is k.

### 8.1. Frequency Arrays and Order Selection

One application is selecting the X-th element in a discrete set of coordinate-compressed values. Each A[i] is the count of elements at coordinate i. Prefix sums tell how many elements appear in the first coordinates.

If X lies in [1, total count], the first position with P[k] >= X identifies the coordinate containing the X-th element.

Necessary condition:

~~~text
1 <= X <= P[n]
~~~

If the total count is 0, there is no element to select.

## 9. Two Pointers for Range Sums When Elements Are Non-Negative

Besides binary search on prefix sums, non-negativity also enables **two pointers / sliding window** to find a subarray with sum reaching a threshold or equaling K in certain problems.

Because expanding the right end never decreases the sum and advancing the left end never increases it, this monotonicity guarantees each pointer traverses the array at most once.

Example finding a non-empty subarray with sum equal to K:

~~~python
def find_subarray_sum_nonnegative(values, target):
    left = 0
    current = 0

    for right, value in enumerate(values):
        current += value

        while left <= right and current > target:
            current -= values[left]
            left += 1

        if current == target and left <= right:
            return (left, right + 1)

    return None
~~~

Complexity: O(n) time, O(1) auxiliary space. The function returns half-open range [left, right+1).

**Important condition:** every element must be non-negative. If negative numbers exist, increasing right can decrease the sum and increasing left can increase it; the window-shrinking rule is no longer valid.

When target = 0 and zero elements are allowed, the function above finds the first non-empty subarray with sum 0. If the problem permits empty subarrays, handle that separately since an empty subarray always has sum 0.

## 10. Counting Subarrays with Sum K When Negative Numbers Exist

If the array contains negative numbers, prefix sums still work, though they are no longer monotonic. We cannot use lower_bound or a sliding window that relies on non-negativity.

We have:

~~~text
sum(A[i:j]) = P[j] - P[i]
~~~

Wanting subarray sum equal to K:

~~~text
P[j] - P[i] = K
P[i] = P[j] - K
~~~

While iterating boundary j from left to right, we need to count how many prior prefix sums equal P[j]-K.

### 10.1. Implementation Using a Hash Map

~~~python
from collections import defaultdict


def count_subarrays_sum_k(values, target):
    frequency = defaultdict(int)
    frequency[0] = 1

    prefix = 0
    answer = 0

    for value in values:
        prefix += value
        answer += frequency[prefix - target]
        frequency[prefix] += 1

    return answer
~~~

Examples:

~~~python
assert count_subarrays_sum_k([1, -1, 1], 1) == 3
assert count_subarrays_sum_k([1, 2, 3], 3) == 2
assert count_subarrays_sum_k([1, -1, 0], 0) == 3
~~~

Time is O(n) on average, space O(n). The hash map stores the occurrence count of each prefix sum seen so far.

### 10.2. Why Must We Initialize frequency[0] = 1?

If a subarray starting at index 0 has sum K, we need to count the prefix before that subarray, which is P[0] = 0. Initializing frequency[0] = 1 counts subarrays starting at the beginning without a special case.

### 10.3. Comparing the Problems

| Problem | Condition | Technique |
| --- | --- | --- |
| Find first boundary P[k] >= X | A[i] >= 0 so P is non-decreasing | Binary search lower_bound |
| Find/count subarrays with sum K | No sign restriction | Prefix sum + hash map |
| Find subarray with sum K via sliding window | A[i] >= 0 | Two pointers |
| Sum of arbitrary range [l, r) | No sign restriction | P[r] - P[l] |

## 11. Prefix Sums When Data Changes

A prefix sum array fits well when data is nearly static:

- Build O(n).
- Each sum query O(1).

However, changing A[i] to a new value changes many subsequent prefixes:

~~~text
P[k] changes for all k > i
~~~

Thus updating one element can cost O(n) if fixing the whole prefix array.

### 11.1. Fenwick Tree (Binary Indexed Tree)

A Fenwick tree supports:

- Updating one element: O(log n).
- Computing a prefix sum: O(log n).
- Computing a range sum via two prefixes: O(log n).

This is a good choice when there are many point updates and prefix/range sum queries.

### 11.2. Segment Tree

A segment tree stores sum information for subranges:

- Updating one element: O(log n).
- Range sum query: O(log n).
- Extensible to min, max, gcd, or any associative combine operation.

### 11.3. Structure Selection Table

| Scenario | Structure to consider |
| --- | --- |
| Static array, many range sum queries | Prefix sum |
| Point updates and prefix/range sums | Fenwick tree |
| Point updates and multiple kinds of range aggregates | Segment tree |
| Threshold search on cumulative sum, non-negative and static | Prefix sum + binary search |
| Threshold search under frequent updates | Fenwick tree with kth/lower_bound search or segment tree |
| Counting subarrays with sum K with negative numbers | Prefix sum + hash map |

## 12. Searching by Cumulative Sum on a Fenwick Tree

When an array stores non-negative frequencies and undergoes updates, we still want to find the position containing the X-th element without rebuilding the prefix array.

A Fenwick tree can find the smallest index with prefix sum >= X by walking the bits of the index, commonly called **binary lifting on a Fenwick tree**.

Necessary conditions:

- Frequencies are non-negative so prefix sums are non-decreasing.
- X satisfies 1 <= X <= total sum.
- The Fenwick tree is built from the current frequencies.

If frequencies can be negative, the interpretation "X-th element" is invalid and prefixes are not monotonic.

### 12.1. Fenwick Tree Supporting X-th Element Selection

The version below stores non-negative frequencies. External indexing is 0-based; the internal BIT array is 1-based.

~~~python
class FenwickFrequency:
    def __init__(self, frequencies):
        self.values = list(frequencies)
        if any(
            not isinstance(value, int)
            or isinstance(value, bool)
            or value < 0
            for value in self.values
        ):
            raise ValueError("frequencies must be non-negative integers")

        self.n = len(self.values)
        self.bit = [0] * (self.n + 1)

        # Bottom-up O(n) build.
        for i, value in enumerate(self.values, start=1):
            self.bit[i] += value
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def add(self, index, delta):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")
        if not isinstance(delta, int) or isinstance(delta, bool):
            raise TypeError("delta must be an integer")
        if self.values[index] + delta < 0:
            raise ValueError("frequency cannot become negative")

        self.values[index] += delta
        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def prefix_sum(self, end):
        """Sum of frequencies[0:end]."""
        if not 0 <= end <= self.n:
            raise IndexError("invalid prefix boundary")

        total = 0
        i = end
        while i > 0:
            total += self.bit[i]
            i -= i & -i
        return total

    def range_sum(self, left, right):
        if not 0 <= left <= right <= self.n:
            raise IndexError("invalid half-open range")
        return self.prefix_sum(right) - self.prefix_sum(left)

    def find_by_order(self, target):
        """Return 0-based index containing the target-th element; None if out of range."""
        if not isinstance(target, int) or isinstance(target, bool):
            raise TypeError("target must be an integer")
        total = self.prefix_sum(self.n)
        if target < 1 or target > total:
            return None

        index = 0
        accumulated = 0
        step = 1 << (self.n.bit_length() - 1)

        while step:
            candidate = index + step
            if (
                candidate <= self.n
                and accumulated + self.bit[candidate] < target
            ):
                index = candidate
                accumulated += self.bit[candidate]
            step >>= 1

        # index is the number of positions whose prefix sum is still < target,
        # which is also the 0-based index of the selected element.
        return index
~~~

Example:

~~~python
fenwick = FenwickFrequency([2, 0, 3, 1])

assert fenwick.prefix_sum(3) == 5
assert fenwick.range_sum(1, 4) == 4
assert fenwick.find_by_order(1) == 0
assert fenwick.find_by_order(2) == 0
assert fenwick.find_by_order(3) == 2
assert fenwick.find_by_order(5) == 2
assert fenwick.find_by_order(6) == 3
assert fenwick.find_by_order(7) is None

fenwick.add(1, 2)
assert fenwick.find_by_order(3) == 1
~~~

Operations add, prefix_sum, and range_sum run in O(log n). find_by_order also runs in O(log n) without rebuilding the prefix array.

### 12.2. Why Does Binary Lifting Return the Right Index?

We search for the largest count of elements whose total frequency is still strictly less than target. Each step tests jumping by a power-of-two segment:

- If adding the candidate segment keeps the sum strictly below target, accept that segment and advance index.
- If it reaches or exceeds target, skip that segment and try a smaller step.

After testing all bits, index equals the number of positions preceding the element holding order target. With 0-based array indexing, index is also the exact position to return.

Non-negative frequencies are mandatory: if any frequency were negative, prefix sums could decrease and jumps could no longer exclude positions in order.

Example:

~~~text
Compressed values: [10, 20, 30, 40]
Frequencies:       [ 2,  0,  3,  1]
Total: 6
~~~

X = 4 belongs to coordinate 30 because:

~~~text
prefix = [0, 2, 2, 5, 6]
first position where prefix >= 4 is k = 3
coordinate = compressed[k-1] = 30
~~~

If X = 0 or X > 6, the query is invalid under the X-th element selection contract.

## 13. Common Mistakes

1. **Using P[r]-P[l-1] with an (n+1)-element prefix:** easily off by one; for [l, r), the formula is P[r]-P[l].
2. **Forgetting P[0] = 0:** queries starting at index 0 require special handling and become error-prone.
3. **Confusing boundary index with element index:** lower_bound on prefix returns k; the element that pushed the sum over the threshold is k-1.
4. **Using binary search when negative numbers exist:** prefixes can decrease, so the predicate is no longer monotonic.
5. **Confusing at least X with equal to X:** lower_bound only finds the first position >= X; check equality if exact match is needed.
6. **Not checking if X exceeds total:** if X > P[n], no position reaches the threshold.
7. **Assuming 0 <= X <= total guarantees a prefix equals X:** there may be gaps between prefix values.
8. **Using sliding window when negative numbers exist:** expanding/shrinking the window no longer changes the sum monotonically.
9. **Forgetting frequency[0] = 1:** misses subarrays starting at the beginning of the array when counting sum K.
10. **Using a prefix array when point updates are frequent:** each update can require fixing O(n) prefixes.
11. **Not specifying empty range behavior:** [l, l) has sum 0; some problems allow only non-empty ranges.
12. **Ignoring numeric types:** sums can exceed fixed-width integer limits in some languages; choose a sufficiently wide type.

## 14. Practice Exercises

**Question 1.** Given A = [2, 5, 1, 4], construct the prefix sum array P.

**Question 2.** Compute the sum of range [1, 4) using prefix sums.

**Question 3.** Why does P have n+1 elements?

**Question 4.** State the sum formula for range [l, r).

**Question 5.** What index condition defines a valid half-open range?

**Question 6.** If all A[i] >= 0, what property does P have?

**Question 7.** Why does lower_bound find the first position P[k] >= X?

**Question 8.** If X > P[n], what is the result of the threshold search?

**Question 9.** To find a prefix equal to X exactly, why must we check P[k] == X after lower_bound?

**Question 10.** Given A = [5, -2, 4]. Why is binary search on prefixes invalid?

**Question 11.** With negative numbers, how can we count subarrays with sum K in O(n) average time?

**Question 12.** Why initialize frequency[0] = 1?

**Question 13.** When is sliding window valid for finding sum K?

**Question 14.** Why is a prefix array unsuitable when there are many point updates?

**Question 15.** When should you choose a Fenwick tree over a prefix array?

**Question 16.** In selecting the X-th element from a frequency array, what is the necessary condition on X?

**Question 17.** Why can a Fenwick tree find the X-th element via binary lifting only when frequencies are non-negative?

<details>
<summary>Answer Hints</summary>

1. P = [0, 2, 7, 8, 12].
2. P[4]-P[1] = 12-2 = 10.
3. There are n+1 boundaries, from before the first element to after the last; P[0] represents the empty sum.
4. sum(A[l:r]) = P[r]-P[l].
5. 0 <= l <= r <= n.
6. P is non-decreasing because P[i+1] = P[i]+A[i] >= P[i].
7. Predicate P[k] >= X is False then True on a non-decreasing sequence; lower_bound finds the first transition boundary.
8. No position exists; return None or non-existent result.
9. Because lower_bound finds the first value greater than or equal to X; it can jump from below X to above X without hitting X.
10. P = [0, 5, 3, 7] drops from 5 to 3, so the threshold predicate can switch from True back to False.
11. Use prefix sums and a frequency hash map, looking up frequency[prefix-K] while scanning.
12. To count the empty prefix before index 0, thereby detecting subarrays starting at the beginning of the array.
13. When all elements are non-negative, so sums change monotonically when expanding/shrinking the window.
14. One update to A[i] affects all P[k] with k>i, potentially requiring O(n).
15. When there are many point updates interleaved with prefix/range sum queries.
16. 1 <= X <= total frequency.
17. Because prefix sums must be non-decreasing; with negative frequencies, a large prefix can drop down and jumps can no longer exclude positions properly.

</details>

## Takeaways

Prefix sums set P[0] = 0 and P[k+1] = P[k] + A[k]. For half-open range [l, r), the sum is P[r]-P[l], giving O(n) preprocessing and O(1) queries. This formula works even when the array contains negative numbers.

If all elements are non-negative, P is non-decreasing. Then lower_bound finds the first boundary P[k] >= X in O(log n); verify X does not exceed the total and distinguish "at least" queries from "exact match" queries. Negative numbers break monotonicity, yet counting subarrays with sum K is still solvable via prefix sums combined with a hash map in O(n) average time. With many point updates, consider a Fenwick tree or segment tree instead of a static prefix array.
