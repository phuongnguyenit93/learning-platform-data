# Monotonic Deque and Sliding Window Extrema

A **monotonic deque** is a technique for retaining candidates that can become the maximum or minimum value in a **sliding window** of a sequence. As the window shifts right, expired elements are evicted; newly entering elements can make some older candidates obsolete. By maintaining a deque (double-ended queue) in monotonic order, we compute the min/max of **all contiguous windows of the same length** in linear time.

The core idea rests on three invariants: **increasing indices**, **monotonic candidate values**, and **all candidates currently inside the window**. The index at the front of the deque immediately provides the extremum. Understanding why deleting candidates never loses the answer and why total deletions have small amortized cost is the key to using the technique correctly.

## 1. The Sliding Window Problem

Given an integer array `a` of `n` elements indexed from `0` to `n - 1`, and an integer `k` satisfying \(1\le k\le n\), the window ending at position `r`, once `r` is large enough, has bounds:

\[
left=r-k+1,\qquad W_r=[left,r],\qquad r\ge k-1.
\]

We want the maximum or minimum of the elements in each window:

\[
M_r=\max\{a[i]\mid r-k+1\le i\le r\},
\quad
m_r=\min\{a[i]\mid r-k+1\le i\le r\}.
\]

There are exactly \(n-k+1\) full windows, corresponding to `r` running from \(k-1\) to \(n-1\).

Example with \(a=[4,2,12,3,8,7,9]\), \(k=3\):

| Window | Values in window | Min | Max |
|---|---|---:|---:|
| Indices `0..2` | `[4, 2, 12]` | 2 | 12 |
| Indices `1..3` | `[2, 12, 3]` | 2 | 12 |
| Indices `2..4` | `[12, 3, 8]` | 3 | 12 |
| Indices `3..5` | `[3, 8, 7]` | 3 | 8 |
| Indices `4..6` | `[8, 7, 9]` | 7 | 9 |

The max result is **[12, 12, 12, 8, 9]** and the min result is **[2, 2, 3, 3, 7]**.

The problem asks for **one extremum value per window**, not the extremum of the whole array or a single aggregate value. If the index where the extremum occurs is also wanted, a rule must be added to handle equal elements.

## 2. Why Optimize?

The direct approach checks each left boundary `l` from `0` to `n - k`, scanning `k` elements in `[l, l + k - 1]`. Across \(n-k+1\) windows, time is:

\[
\Theta((n-k+1)k).
\]

Auxiliary space can be \(O(1)\), excluding the output array. If `k` is near `n / 2`, operation count is \(\Theta(n^2)\), even though adjacent windows share most of their elements.

A heap can manage extremum candidates, yet requires handling elements that have left the window (e.g., lazy deletion) and typically costs \(O(\log n)\) per operation. Balanced trees or segment trees are useful for variants with arbitrary updates or range queries, whereas for **a fixed window sliding continuously rightward**, a monotonic deque achieves \(O(n)\) total time and \(O(k)\) auxiliary space.

## 3. The Deque Stores Indices, Not Just Values

A deque supports insertion/deletion at both the front and back. In this algorithm, the deque stores **element indices**. Indices are required so we can detect when a candidate has fallen out of the window, especially when the sequence contains duplicate values.

For **maximum**, deque `Dmax` maintains these invariants after processing position `r`:

1. **Index order:** indices in the deque strictly increase from front to back; a new index is always appended at the back.
2. **Validity:** every index belongs to the current window, i.e., is at least `left = r - k + 1`; while the window has fewer than `k` elements, all read indices remain kept unless dominated.
3. **Monotonic values:** when removing older elements equal to the new element, values corresponding to indices in the deque are **strictly decreasing** from front to back.
4. **Front yields maximum:** `a[Dmax.front]` is the window maximum once the window is full.

For **minimum**, deque `Dmin` keeps values **strictly increasing** and its front yields the minimum.

The deque does not need to store every element in the window: indices dominated by a later element are discarded. This is what saves work.

## 4. Three Update Operations When the Window Shifts

Suppose we are adding the new element at index `r` to the window. The left boundary of the window is `left = r - k + 1`.

**A. Remove expired elements from the front.** While the index at the front is **strictly less than `left`**, remove it from the deque. Because indices increase, only the front can hold expired indices. The exact condition is `index < left`, equivalent to `index <= r - k`; never remove `index == left`, because it is still valid.

**B. Remove dominated candidates from the back.**

- For max: repeatedly remove back candidates whose value is **less than or equal to** `a[r]`.
- For min: repeatedly remove back candidates whose value is **greater than or equal to** `a[r]`.

**C. Append `r` to the back.** Then, whenever `r >= k - 1`, output the value at the front.

Pseudocode for **max**:

~~~text
D = empty deque
for r = 0 .. n - 1:
    left = r - k + 1

    while D is not empty and D.front < left:
        remove front

    while D is not empty and a[D.back] <= a[r]:
        remove back

    append r to back

    if r >= k - 1:
        output a[D.front]
~~~

To find **min**, change the back-removal comparison from `<=` to `>=`. If both are needed, maintain two deques and update both in the same pass.

**Why can we remove from the back?** Suppose `j < r` and `a[j] <= a[r]` when finding max. Every future right-shifted window that still contains `j` also contains `r`, because `r` lies after `j`. The element at `r` is at least as large as `a[j]` and **expires later**. Therefore `j` can never be a better candidate than `r` in any future window: removing `j` is safe. For min, the symmetric argument applies when `a[j] >= a[r]`.

Note: step A handles **positional expiration**; step B handles **value dominance**. Omitting either step causes wrong answers.

## 5. Step-by-Step Simulation of the Max Deque

With `a = [4, 2, 12, 3, 8, 7, 9]`, `k = 3`, representing the deque as `index:value` pairs (e.g., `2:12` means `a[2] = 12`):

| `r` | `a[r]` | `left` | Max deque after update | Output max |
|---:|---:|---:|---|---:|
| 0 | 4 | -2 | `[0:4]` | `< k` elements |
| 1 | 2 | -1 | `[0:4, 1:2]` | `< k` elements |
| 2 | 12 | 0 | `[2:12]` | **12** |
| 3 | 3 | 1 | `[2:12, 3:3]` | **12** |
| 4 | 8 | 2 | `[2:12, 4:8]` | **12** |
| 5 | 7 | 3 | `[4:8, 5:7]` | **8** |
| 6 | 9 | 4 | `[6:9]` | **9** |

Notable steps:

- At `r = 2`, element `12` is greater than `2` and `4`, so both older candidates are removed from the back. The deque front becomes `2:12`.
- At `r = 4`, `8` removes `3:3` from the back, but does not remove `2:12` since `12 > 8`.
- At `r = 5`, the window is `[3, 5]`, index `2` has expired and is removed from the front; the new front `4:8` gives `8`.
- At `r = 6`, `9` dominates `7` and `8`; the deque retains only `6:9`.

Whenever the window has `k` elements, the front always points to a valid extremum position. Removed elements never need to be revisited.

## 6. Handling Multiple Equal Values

The back-removal condition affects which **position** is chosen when multiple elements tie for min/max.

For max:

- Using **`<=`**: when the new element equals an older element, remove the older copy. The deque is **strictly decreasing**; the preferred extremum position is the **newest** valid copy.
- Using **`<`**: retain equal copies. The deque is **non-increasing**; if the extremum index is needed, the front favors the **oldest** valid position.

For min: use `>=` to favor the newest copy, or `>` to favor the oldest copy.

Example: `a = [5, 5, 4, 5]`, `k = 2`. Every window has max `5`, yet the chosen extremum index differs depending on the tie-breaking rule. If a problem needs only the **extremum value**, both rules are correct and have identical complexity. If it requires the leftmost or rightmost index of the extremum, state the rule in the specification and use the matching comparison operator.

Do not claim "front is always the first position with the max value" if using `<=`: front only guarantees **a position with the max value**.

## 7. Proof of Correctness

Proof for `Dmax`; `Dmin` is completely analogous with inequalities reversed.

**Base case.** Before reading any element, the deque is empty. After the first element, its valid index is added; indices increase, values are monotonic, and the front is the maximum of the scanned prefix.

**Inductive step.** Assume after processing `r - 1`, the deque retains the exact necessary candidates.

1. When the left boundary shifts to `left`, removing indices `< left` from the front eliminates all expired candidates. Increasing index order guarantees no expired element sits behind a valid one.
2. For the new element `a[r]`, every index removed from the back has value `<= a[r]`. The new element appears later, stays in every future window still containing the old index, and is no smaller. Hence removed indices are unnecessary for determining future maxima.
3. Appending `r` at the back preserves increasing index order. Candidates remaining at the back before appending all have value `> a[r]`, so values in the deque remain strictly decreasing.
4. Every element inside the window is either in the deque or was dominated by a later element at least as large. Among unremoved candidates, the front has the largest value. Because removed elements cannot beat the candidates that dominated them, the front is the true window maximum.

By induction, at every `r >= k - 1`, `a[Dmax.front]` is the exact maximum of window `[r - k + 1, r]`. Symmetrically, `a[Dmin.front]` is the exact minimum. The algorithm emits one value for each `r` from `k - 1` to `n - 1`, missing and duplicating no windows.

## 8. Amortized Time and Space Analysis

Both deletion loops at a single step can run multiple times. In the worst case for a **single step**, a very large element can pop up to `k` candidates from the max deque, so you cannot claim every individual element is processed in O(1) worst-case time.

However, across **all `n` steps**:

- Each index is added **exactly once** to each deque.
- Once removed from a deque, an index is **never re-added**.
- Thus each index is removed **at most once** (either from front or back) per deque.

Total additions are `n` and total removals do not exceed `n` per deque. Total checks and deque-end accesses are O(n); this is **amortized analysis**. Maintaining two deques remains O(n) time, differing only by a constant factor.

Each deque holds only indices within the active window, so it contains at most `k` elements: **O(k)** auxiliary space. When returning two result arrays, each of length `n - k + 1`, **output space** is \(\Theta(n-k+1)\) per array. Total space excluding input is \(O(k+n-k+1)=O(n)\), while the **algorithm's own working space** is \(O(k)\).

If processing online—streaming each result to a consumer without storing them all in a list—working space stays O(k) (excluding downstream storage and I/O buffers). Still, all `n - k + 1` extrema must be emitted if the specification demands full output.

## 9. Java 17+: Program Finding Both Min and Max Simultaneously

Use Java's **`ArrayDeque<Integer>`** to store indices. Both deques are updated at each position `r`. Result arrays have length `n - k + 1` and are written only once the window holds `k` elements.

Save the code below as **`SlidingWindowExtrema.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Objects;

public class SlidingWindowExtrema {
    record Result(int[] minimums, int[] maximums) {}

    static Result findExtrema(int[] a, int k) {
        Objects.requireNonNull(a, "array");
        if (k < 1 || k > a.length) {
            throw new IllegalArgumentException("k must be in [1, n]");
        }

        int n = a.length;
        int outputSize = n - k + 1;
        int[] minimums = new int[outputSize];
        int[] maximums = new int[outputSize];

        ArrayDeque<Integer> minDeque = new ArrayDeque<>();
        ArrayDeque<Integer> maxDeque = new ArrayDeque<>();

        for (int r = 0; r < n; r++) {
            int left = r - k + 1;

            // Remove indices outside this window.
            while (!minDeque.isEmpty() && minDeque.peekFirst() < left) {
                minDeque.removeFirst();
            }
            while (!maxDeque.isEmpty() && maxDeque.peekFirst() < left) {
                maxDeque.removeFirst();
            }

            // Increasing values for minimum.
            while (!minDeque.isEmpty() && a[minDeque.peekLast()] >= a[r]) {
                minDeque.removeLast();
            }

            // Decreasing values for maximum.
            while (!maxDeque.isEmpty() && a[maxDeque.peekLast()] <= a[r]) {
                maxDeque.removeLast();
            }

            minDeque.addLast(r);
            maxDeque.addLast(r);

            if (r >= k - 1) {
                int outputIndex = r - k + 1;
                minimums[outputIndex] = a[minDeque.peekFirst()];
                maximums[outputIndex] = a[maxDeque.peekFirst()];
            }
        }
        return new Result(minimums, maximums);
    }

    public static void main(String[] args) {
        int[] a = {4, 2, 12, 3, 8, 7, 9};
        int k = 3;
        Result result = findExtrema(a, k);

        System.out.println("Input: " + Arrays.toString(a));
        System.out.println("Window size: " + k);
        System.out.println("Minimums: " + Arrays.toString(result.minimums()));
        System.out.println("Maximums: " + Arrays.toString(result.maximums()));
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac SlidingWindowExtrema.java
java SlidingWindowExtrema
~~~

Expected output on stdout:

~~~text
Input: [4, 2, 12, 3, 8, 7, 9]
Window size: 3
Minimums: [2, 2, 3, 3, 7]
Maximums: [12, 12, 12, 8, 9]
~~~

**Implementation explanation:**

- **`peekFirst()`** inspects the extremum candidate index; **`a[index]`** reads the value.
- **`removeFirst()`** evicts expired indices, whereas **`removeLast()`** removes dominated candidates. These two operations serve distinct roles.
- `minDeque` uses `>=` and `maxDeque` uses `<=`. Thus remaining values in each deque are strictly increasing or strictly decreasing respectively.
- At `r = k - 1`, the first window reaches `k` elements and output index is `0`. At `r = n - 1`, output index is `n - k`.
- The code uses **`Objects.requireNonNull`** to reject null arrays with `NullPointerException`; if `k < 1` or `k > n`, it throws `IllegalArgumentException`. Rejecting invalid inputs is the example's contract choice.
- Because `Integer` boxes `int` indices, `ArrayDeque<Integer>` incurs boxing and object overhead. If RAM/GC pressure is critical, a deque can be implemented over a primitive `int[]` array with two pointers; asymptotic complexity stays the same.

**`findExtrema`** takes \(\Theta(n)\) time and \(O(k)\) auxiliary space for the two deques, plus \(\Theta(n-k+1)\) output space per array. For each new element, the program processes both min and max in the same pass.

## 10. Edge Cases to Test

| Case | Result or rule |
|---|---|
| `k = 1` | Each window has one element, so `min = max =` that element; output equals the original sequence |
| `k = n` | Only one window; returns `min` and `max` of the whole array |
| All negative values | Algorithm remains accurate because it compares elements rather than defaulting max to `0` |
| Many equal elements | Extremum value is unchanged; `<` vs `<=` affects which index is favored on ties |
| Increasing sequence | `maxDeque` usually holds only the newest candidate; `minDeque` keeps unexpired candidates |
| Decreasing sequence | `minDeque` usually holds only the newest candidate; `maxDeque` keeps unexpired candidates |
| `k = 0` or `k > n` | Handling must be specified; the Java example throws `IllegalArgumentException` |
| Empty array | No valid `k` exists under the `1 <= k <= n` contract in the Java example |
| Null array | The Java example throws `NullPointerException` |
| Window has `< k` elements | No value emitted yet; if extrema for shorter prefixes are required, adjust spec and emission point |

Some problems ask for **extremum positions** rather than just values. The deque already holds indices; simply return the front index instead of `a[front]` and apply the tie-breaking rule from Section 6.

The window in this lesson slides strictly rightward and never reclaims discarded positions. If a window can **expand backward to the left**, deleted candidates cannot restore themselves, so this algorithm cannot be directly applied to arbitrary range queries.

For windows defined by **timestamps** instead of a fixed element count, expiration must be checked against time. If events arrive out of timestamp order, simply replacing indices with timestamps violates the processing-order assumption; additional sorting/buffering or another structure is required.

## 11. When to Use Another Technique

| Requirement | Suggested structure | Reason |
|---|---|---|
| Max/min for all fixed-size windows shifting one way | **Monotonic deque** | O(n) total, O(k) auxiliary space |
| Only one window of `k` elements | Direct scan | O(k), simpler |
| Many arbitrary range min/max queries on immutable sequence | Sparse table / static RMQ | Preprocesses for fast queries |
| Many queries and value updates | Segment tree | Range updates and queries typically O(log n) |
| Median or quantiles in window | Balanced heaps, multiset, order-statistic structure | Min/max deque does not maintain element ranks |
| Both extrema simultaneously in an online stream | Two monotonic deques | Each incoming element updates both extrema |

Not every "window" problem should use a monotonic deque. This technique is tailored specifically for **min/max** when window boundaries advance in one direction. For window sums, prefix sums or rolling-sum updates are simpler; for medians, rank-maintaining structures are needed.

## 12. Common Implementation Mistakes

1. **Storing only values** without indices, making it impossible to know which copy expired when duplicates exist.
2. **Wrong expiration condition:** evict when `index < left`; do not evict when `index == left`, because it is still inside the window.
3. **Inverted comparison sign:** max pops back values `<=` new value; min pops back values `>=` new value.
4. **Evicting only from the front without popping dominated elements at the back**, breaking monotonicity.
5. **Popping from the back without checking front expiration**, allowing the front to point to an element that already left the window.
6. **Emitting results before `r = k - 1`**, producing undersized windows outside the specification.
7. **Mistaking O(k) work in one multi-pop step for O(nk) total time**, even though each index is removed at most once.
8. **Reporting O(k) as total RAM** when the program also returns two output arrays of length `n - k + 1`.
9. **Claiming front is the leftmost max index** when `<=` was used and equal values were evicted.
10. **Skipping validation of `k`**, risking front access on an empty deque or invalid output array allocation.

## 13. Self-Check Exercises

**Exercise 1.** Given `a = [-4, -2, -7, -1]`, `k = 2`, what are the maxima of the three windows?

**Answer:** `[-2, -2, -1]`. Initializing a maximum to `0` would fail on all-negative numbers.

**Exercise 2.** With `a = [5, 5, 4, 5]`, `k = 2`, if the **leftmost index** of the max is required, use `<` or `<=` when removing elements from the back of `maxDeque`?

**Answer:** Use **`<`** to retain equal-valued elements, so the front favors the oldest valid copy.

**Exercise 3.** A single step might remove `100` indices from the back. Why is total time still O(n)?

**Answer:** Each index is added once and can be removed at most once. Total additions/removals across `n` indices remain linear.

**Exercise 4.** When `k = n`, how many elements can the deque hold and how many entries does each result array have?

**Answer:** The deque holds at most `n` indices, while each result array has only one entry since `n - k + 1 = 1`.

**Key takeaway:** store **indices** in increasing order, evict **front when expired**, pop **back when dominated by the new candidate**, and read min/max at **front**. Three clean invariants process every window in **O(n) total time and O(k) auxiliary space**.
