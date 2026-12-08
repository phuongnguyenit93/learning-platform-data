# Fixed-Size Sliding Window

A **fixed-size sliding window** is a technique for processing **contiguous segments of exactly `k` elements** in a sequence. Instead of recomputing information for each segment from scratch, we maintain a state for the current window, **remove the contribution of the element leaving the window**, and **add the contribution of the new element entering**. For quantities updatable in O(1), such as sums, this technique reduces time complexity from O(nk) down to **O(n)**.

This is an **algorithmic design pattern** in sequence processing. The input sequence may be stored as an array, list, or string; the window is a **contiguous range of indices**, not necessarily a copied subarray. The concept of a "window" simply denotes the active group of elements and the rule for shifting it.

## 1. Sample Problem and Window Representation

Given an array `a` of `n` elements and an integer `k` satisfying **1 ≤ k ≤ n**, find the **maximum sum among all contiguous segments of exactly `k` elements**.

Example:

```text
a = [2, -1, 3, 4, -2, 5, 1]
k = 3

Window 0: [ 2, -1,  3]               sum 4
Window 1:     [-1,  3,  4]           sum 6
Window 2:         [ 3,  4, -2]       sum 5
Window 3:             [ 4, -2,  5]   sum 7  <- maximum
Window 4:                 [-2, 5, 1] sum 4
```

Each window has exactly `k` elements; windows can **overlap**. For starting index `s`, the window is:

- **Closed interval form:** `[s, s + k - 1]`, both ends inclusive.
- **Half-open interval form:** `[s, s + k)`, including `s` and excluding `s + k`.
- Valid starting indices: `s = 0, 1, ..., n - k`.
- **Number of windows:** `n - k + 1` when `1 ≤ k ≤ n`.

Because `k` is **fixed**, shifting one position to the right always **removes one element on the left** and **adds one element on the right**. This distinguishes it from a variable-size sliding window, where two pointers can move independently to satisfy a condition.

### Why Is the Naive Approach Slower?

A direct approach loops over each starting index `s`, then sums the `k` elements `a[s] ... a[s+k-1]`. There are `n - k + 1` windows, each taking `k` additions, giving **O((n - k + 1)k)** time. When `k` is around `n / 2`, this is O(n²). However, if `k = 1` or `k = n`, the specific bound can still be O(n), so one should not claim the naive approach is always "O(n²)" for every `k`.

The sliding window technique reuses the previous window's result and performs far fewer operations.

## 2. Sliding Formula: Subtract Outgoing Element, Add Incoming Element

Let `S(s)` be the sum of the window starting at `s`:

```text
S(s) = a[s] + a[s+1] + ... + a[s+k-1]
```

The next window, starting at `s + 1`, drops `a[s]` and adds `a[s + k]`. Because the middle elements stay the same:

**State transition formula:**

```text
S(s+1) = S(s) - a[s] + a[s+k]
```

This formula applies only when **a next window exists**, i.e., `s + 1 ≤ n - k`. To avoid index confusion, it can be written using `right`, the index of the **newly entering** element:

```java
windowSum += a[right];         // Add new right end
windowSum -= a[right - k];     // Drop old left end
```

Here `right` runs from `k` to `n − 1`; the new window starts at `right - k + 1`.

Example with `k = 3` and initial sum `4`:

- Move to window 1: `4 - a[0] + a[3] = 4 - 2 + 4 = 6`.
- Move to window 2: `6 - a[1] + a[4] = 6 - (-1) + (-2) = 5`.
- Move to window 3: `5 - a[2] + a[5] = 5 - 3 + 5 = 7`.
- Move to window 4: `7 - a[3] + a[6] = 7 - 4 + 1 = 4`.

Having **negative numbers** does not break the formula. We add/subtract the exact entering/leaving elements without assuming the sum will increase or decrease when sliding.

## 3. Step-by-Step Implementation Procedure

For `1 ≤ k ≤ n`:

1. **Initialize:** compute the sum of the first `k` elements, corresponding to window `[0, k)`. This takes O(k).
2. **Record the first window:** if finding the maximum sum, set `bestSum = windowSum` and `bestStart = 0`.
3. **Slide the window:** for each `right = k, k + 1, ..., n - 1`, add `a[right]` and subtract `a[right - k]`.
4. **Update result:** after sliding, the new window starts at `right - k + 1`. Compare the current sum with the best result or record the window's output.
5. **Return result:** for maximum sum, return the best sum and starting index; if returning all windows, memory is needed to store all results.

Pseudocode easily ported to many languages:

```text
require 1 <= k <= n
sum = sum(a[0], ..., a[k-1])
best = sum
bestStart = 0

for right = k .. n-1:
    sum = sum - a[right-k] + a[right]
    start = right-k+1
    if sum > best:
        best = sum
        bestStart = start

return (best, bestStart)
```

Above, `>` is used (not `>=`) to **keep the earliest window when multiple windows tie for the largest sum**. If the latest window is required, change the condition or define a different tie-breaking rule explicitly.

### Two Indexing Styles

Both are correct if used consistently:

- **By starting index `s`:** compute `S(0)`; as `s` goes from `1` to `n - k`, update `sum += a[s + k - 1] - a[s - 1]`.
- **By new right endpoint `right`:** compute `S(0)`; as `right` goes from `k` to `n - 1`, update `sum += a[right] - a[right - k]`.

Do not mix `s` and `right` in the same expression without clarifying their meanings. Off-by-one index errors are the most common pitfall of this technique.

## 4. Proving Correctness via Loop Invariants

We prove the maximum window sum algorithm is correct for any array of `n` elements with `1 ≤ k ≤ n`.

**Invariant 1 — Window sum:** after initialization and after each slide, `windowSum` equals **the sum of the exact `k` elements in the current window**.

- **Base case:** the initialization loop sums `a[0], ..., a[k - 1]` accurately, so the invariant holds for the first window.
- **Maintenance:** assume `windowSum = S(s)`. The new window `[s + 1, s + k + 1)` shares `k − 1` elements, dropping only `a[s]` and adding `a[s + k]`. Assigning `windowSum = windowSum - a[s] + a[s + k]` yields `windowSum = S(s + 1)`.
- **Conclusion:** by induction, the sum is computed accurately for **every** window.

**Invariant 2 — Best result:** after inspecting the current window, `bestSum` is the largest sum among **all windows scanned so far**; `bestStart` is the first position achieving that sum.

- **Base case:** only the first window has been examined, so `best` takes the first value at index `0`.
- **Maintenance:** if the new sum is strictly greater than `best`, update both sum and position. If smaller or equal, keep `best`; in particular, ties retain the earlier position.
- **Termination:** each slide increments the starting index by `1`, from `0` to `n − k`. After examining all `n - k + 1` windows, `best` is the global optimum under the chosen tie-breaking rule.

**Termination proof:** the initial sum loop runs `k` finite iterations. The sliding loop runs `n − k` finite iterations. We can pick the decreasing variant `V = n - right` in the sliding loop (before each iteration `right < n`), decreasing by `1` as `right` increases. Hence the algorithm terminates.

Key point: the **window sum** invariant only establishes that the sliding arithmetic is right; the **best result** invariant proves the answer selection is right.

## 5. Time and Space Analysis

Assuming array access and integer addition/subtraction take O(1):

| Step | Count / cost |
| --- | --- |
| Validate `k` and `n` | O(1) |
| Initialize first window sum | O(k) |
| Slide from first to last window | `n − k` times, O(1) each |
| Update `best` | O(1) per slide |
| **Total time** | **O(k + (n - k)) = O(n)** |
| **Auxiliary space when returning only `best`** | **O(1)** |
| **Space if storing sums of all windows** | **O(n - k + 1)** for the result array |

With `n ≥ k ≥ 1`, the algorithm must read every element that can affect the result, so an O(n) scan is natural in the general model. A loop with O(n) iterations is **not enough** to claim O(n) time if each window's state requires O(k) or O(log k) recomputation. The actual **update cost** must be analyzed.

When returning `long[]` or a list of all windows, **output** space must be separated from **working auxiliary space**. Tracking a rolling sum needs only one `long` variable, whereas returning all sums requires allocating `n − k + 1` slots.

### Comparison with Prefix Sums

A **prefix sum** array stores `prefix[i] = a[0] + ... + a[i - 1]`, so the sum of window `[s, s + k)` is `prefix[s + k] - prefix[s]`. Preprocessing is O(n), each range sum query is O(1), and extra memory is O(n).

- For **one pass over all windows of the same `k`**, a rolling sum is usually simpler with only O(1) auxiliary space.
- For **many arbitrary range sum queries** or varying `k` values on a static sequence, prefix sums may be more convenient.
- If the sequence receives frequent element updates, static prefix sums require recomputation or a dynamic update/query structure such as a Fenwick tree or segment tree. That is a different requirement from sliding a fixed window.

## 6. Common Variants That Keep `k` Fixed

### 6.1 Minimum Sum, Moving Average, and Counting Windows Above Threshold

From `windowSum`:

- **Minimum sum:** initialize `minSum` with the first window sum, and update whenever `windowSum < minSum`.
- **Moving average:** window average equals `windowSum / k`. Use floating-point division so fractional parts are not lost, e.g., `(double) windowSum / k`.
- **Counting windows meeting a threshold:** after obtaining each sum, if `windowSum >= threshold`, increment a counter. Counting does not require storing individual sums.
- **Detecting one qualifying window:** can exit early if any single qualifying window suffices, though the condition may not be monotonic when the array contains negative numbers.

Each problem must specify "exactly `k` elements", the comparison operator, and equality handling.

### 6.2 Number of Distinct Values in Each Window

Given `[2, 1, 2, 3, 1]`, `k = 3`, the windows are:

```text
[2, 1, 2] -> 2 distinct values
[1, 2, 3] -> 3 distinct values
[2, 3, 1] -> 3 distinct values
```

We cannot update the **number of distinct elements** simply by subtracting `1`/adding `1`, because the value leaving the window may have another copy still inside. A **frequency map** is needed:

1. Count frequencies of the `k` elements in the first window.
2. When sliding, decrement the leaving element's frequency; if it drops to `0`, remove it from the map.
3. Increment the entering element's frequency.
4. The number of keys with positive frequency is the current distinct count.

With `HashMap<Integer, Integer>`, expected update cost is O(1) per step, making the whole problem O(n) expected time, using O(min(k, U)) space for the frequency map where `U` is the number of distinct possible values, plus O(n − k + 1) if returning all counts. Hash map operations do not carry an absolute worst-case O(1) guarantee across all inputs.

### 6.3 Maximum/Minimum in Each Window

You cannot apply a rule like "new max = old max − old element + new element." When the maximum element leaves the window, the largest remaining candidate must be found.

- Rescanning every window: O(nk) directly.
- Using a **monotonic deque** holding candidate indices in decreasing order of value: O(n) total time and O(k) space, because each index enters and leaves the deque at most once.
- Using a balanced tree/multiset: typically O(n log k), trading speed for support of other updates/queries.

This is still a **window of `k` elements**, yet the **state maintained** and update algorithm differ. "O(n) sliding window" holds only when the structure and maintenance operations match that complexity.

## 7. Complete Java 17+ Program

The program below demonstrates: sums of all `k`-element windows, maximum-sum window with index range, counting windows above a threshold, and distinct counts per window. Sums use `long` to prevent overflow when adding many `int` values; average output casts to `double`. All methods consistently **accept only `k` from `1` to `n`**, because windows of length `0` or longer than the sequence are undefined here.

Save the entire code to file **`FixedSlidingWindow.java`**:

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Locale;

public class FixedSlidingWindow {
    record BestWindow(long sum, int start, int endExclusive) {}

    static void requireValidWindow(int[] a, int k) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
        if (k <= 0 || k > a.length) {
            throw new IllegalArgumentException("require 1 <= k <= length");
        }
    }

    static long[] allWindowSums(int[] a, int k) {
        requireValidWindow(a, k);
        long[] result = new long[a.length - k + 1];
        long sum = 0;
        for (int i = 0; i < k; i++) {
            sum += a[i];
        }
        result[0] = sum;

        for (int right = k; right < a.length; right++) {
            sum += a[right];
            sum -= a[right - k];
            result[right - k + 1] = sum;
        }
        return result;
    }

    static BestWindow maxSumWindow(int[] a, int k) {
        requireValidWindow(a, k);
        long sum = 0;
        for (int i = 0; i < k; i++) {
            sum += a[i];
        }

        long bestSum = sum;
        int bestStart = 0;
        for (int right = k; right < a.length; right++) {
            sum += a[right];
            sum -= a[right - k];
            int start = right - k + 1;
            if (sum > bestSum) {
                bestSum = sum;
                bestStart = start;
            }
        }
        return new BestWindow(bestSum, bestStart, bestStart + k);
    }

    static int countSumsAtLeast(int[] a, int k, long threshold) {
        requireValidWindow(a, k);
        long sum = 0;
        for (int i = 0; i < k; i++) {
            sum += a[i];
        }
        int count = sum >= threshold ? 1 : 0;
        for (int right = k; right < a.length; right++) {
            sum += a[right];
            sum -= a[right - k];
            if (sum >= threshold) {
                count++;
            }
        }
        return count;
    }

    static int[] distinctCounts(int[] a, int k) {
        requireValidWindow(a, k);
        Map<Integer, Integer> freq = new HashMap<>();
        int[] result = new int[a.length - k + 1];

        for (int i = 0; i < k; i++) {
            freq.merge(a[i], 1, Integer::sum);
        }
        result[0] = freq.size();

        for (int right = k; right < a.length; right++) {
            int leaving = a[right - k];
            int newCount = freq.get(leaving) - 1;
            if (newCount == 0) {
                freq.remove(leaving);
            } else {
                freq.put(leaving, newCount);
            }

            freq.merge(a[right], 1, Integer::sum);
            result[right - k + 1] = freq.size();
        }
        return result;
    }

    public static void main(String[] args) {
        int[] values = {2, -1, 3, 4, -2, 5, 1};
        int k = 3;

        long[] sums = allWindowSums(values, k);
        BestWindow best = maxSumWindow(values, k);
        System.out.println("All sums: " + Arrays.toString(sums));
        System.out.println("Best: sum=" + best.sum()
                + ", range=[" + best.start()
                + ", " + best.endExclusive() + ")");
        System.out.println("Count sums >= 5: "
                + countSumsAtLeast(values, k, 5));
        System.out.println("Average of best: "
                + String.format(Locale.ROOT, "%.2f",
                        (double) best.sum() / k));
        System.out.println("Distinct counts: "
                + Arrays.toString(distinctCounts(
                        new int[]{2, 1, 2, 3, 1}, 3)));
        System.out.println("All-negative best: "
                + maxSumWindow(new int[]{-5, -2, -8}, 2).sum());
        System.out.println("Tie earliest start: "
                + maxSumWindow(new int[]{1, 2, 1, 2}, 2).start());
        System.out.println("k equals n: "
                + Arrays.toString(allWindowSums(
                        values, values.length)));
    }
}
```

Compile and run:

```bash
javac FixedSlidingWindow.java
java FixedSlidingWindow
```

Exact output:

```text
All sums: [4, 6, 5, 7, 4]
Best: sum=7, range=[3, 6)
Count sums >= 5: 3
Average of best: 2.33
Distinct counts: [2, 3, 3]
All-negative best: -7
Tie earliest start: 0
k equals n: [12]
```

**Output explanation:** there are `5` windows of length `3` with sums `4, 6, 5, 7, 4`. The maximum sum `7` corresponds to the half-open range `[3, 6)`, i.e., `[4, -2, 5]`. Three windows have sum at least `5`. The best window's average is `7/3`, printed to two decimal places as `2.33`. Sequence `[2, 1, 2, 3, 1]` yields `2, 3, 3` distinct values respectively. With all negative numbers, `best` **must be initialized from the first window**; initializing to `0` would produce the wrong result.

**Cost per method:**

- `maxSumWindow` and `countSumsAtLeast`: O(n) time and O(1) auxiliary space.
- `allWindowSums`: O(n) time; O(n − k + 1) space for the result array.
- `distinctCounts`: O(n) **expected** time when hash map operations are O(1) expected; frequency map uses O(k) worst-case space, plus O(n − k + 1) for the output. Specifically, the map holds at most `k` keys; it never grows unbounded because keys reaching frequency `0` are removed.

The file uses `record` syntax introduced in Java 16, so **Java 17+** runs it cleanly.

## 8. Edge Cases, Index Bugs, and API Contract Choices

| Case | Result or reasonable handling |
| --- | --- |
| `k = 1` | Exactly `n` windows, each a single element; max sum equals max element |
| `k = n` | Exactly one window, sum equals total array sum; sliding loop does not run |
| `k = 0` | No positive-length window; this example **throws `IllegalArgumentException`** |
| `k > n` | No window of `k` elements exists; this example **throws `IllegalArgumentException`** |
| `k < 0` | Invalid length; this example **throws `IllegalArgumentException`** |
| Empty array `n = 0` | Under contract `k ≥ 1`, no valid `k` exists; example rejects |
| Null array | Example rejects with `IllegalArgumentException` |
| All negative numbers | Initialize `best` from the first window, do not default to `0` |
| Multiple windows tie for best sum | Example keeps the **earliest** position because it updates only when strictly greater |
| `int` sum can overflow | Use `long` for accumulator and sum outputs |
| Leaving element has duplicate copies | With a frequency map, remove the key only when its count drops to `0` |

**Off-by-one warning:** at `right = k`, the entering element is `a[k]` and the leaving element is `a[0]`; the start position after sliding is `1`. At `right = n - 1`, the final window starts at `n - k`. The loop runs only while `right < n`; using `right <= n` goes out of bounds.

**Do not reallocate a slice per window:** calling `Arrays.copyOfRange(a, start, start + k)` each iteration copies `k` elements and pushes time and allocation volume up to O(nk). Sliding a window needs **indices and an updated state**, not a fresh array for every segment.

**Arithmetic and precision:** an `int` sum can overflow even when summing just a few large values; e.g., the sum of two `Integer.MAX_VALUE` elements overflows `int`. For `int[]` arrays of valid Java lengths, `long` is sufficient to represent the integer sum of elements; if data uses types with different precision or magnitude, choose an appropriate numeric type. For averages, integer division `sum / k` truncates decimals; cast to `double` when floating-point approximation is acceptable.

## 9. Fixed Window vs. Variable Window

Example: "Find the **maximum sum of exactly `k` contiguous elements**" is a fixed window. "Find the **shortest subarray** with sum at least `T`" does not fix the length ahead of time; it can be a variable-size window with separate rules for advancing both ends.

| Property | Fixed window | Variable-size window |
| --- | --- | --- |
| Length | Always exactly `k` | Depends on problem condition |
| Left/right endpoints | Advance together by `1` once `k` elements are reached | May advance independently |
| Sum update formula | Drop one, add one | May add multiple or drop multiple per condition |
| Typical examples | `k`-day moving average, max sum of `k` elements | Shortest subarray meeting threshold under valid assumptions |
| Reasoning risks | Wrong bounds, wrong `k`, missing first window | Monotonicity, negative numbers, shrinking condition |

Do not blindly apply "expand until satisfied, then shrink while satisfied" to arrays with negative numbers without proving monotonicity. Conversely, a fixed-size window of length `k` **works accurately with negative numbers**, because every transition is simply an algebraic addition and subtraction.

## 10. Common Pitfalls and How to Fix Them

1. **Forgetting the first window:** updating only in the `right = k .. n - 1` loop without checking the initial sum skips index `0`. When `k = n`, no window would be checked at all.
2. **Subtracting the wrong element:** when `right` is the new element, subtract `a[right - k]`, not `a[right - k + 1]`. Index `right - k + 1` belongs to the new window.
3. **Reading past the end:** the last new element is `a[n - 1]`. Check `right < n` and `1 ≤ k ≤ n`.
4. **Initializing `best` to `0`:** fails when all window sums are negative; use the first window's sum.
5. **Confusing length `k` with number of windows:** there are `n − k + 1` windows, not `n` or `n − k`.
6. **Ignoring tie-breaking rules:** updating with `>` keeps the first optimal window; `>=` keeps the last one among ties.
7. **Assuming every statistic updates in O(1):** sum has a simple O(1) update; per-window maximum needs a different structure to stay fast.
8. **Forgetting output takes space too:** returning one best sum uses O(1) auxiliary space, whereas returning `n − k + 1` sums requires an output array.
9. **Using `int` for large sums:** can overflow even when every individual element is a valid `int`; use `long`.
10. **Removing frequency keys too early:** with duplicates, a leaving value may still appear elsewhere inside the window; decrement first and delete only at `0`.
11. **Not distinguishing "contiguous" from "arbitrary selection":** sliding window considers only contiguous subarrays; choosing any `k` elements is a different problem.
12. **Not proving state maintenance:** code passing a few small tests is not a guarantee; the window sum invariant justifies the formula for all valid `k`.

## 11. Self-Check Exercises with Answers

**Exercise 1.** Given `a = [1, 4, -3, 2, 6]` and `k = 2`, list all window sums, the maximum sum, and its starting index (0-based).

**Answer:** the windows have sums `5, 1, -1, 8`. Maximum sum is **8**, starting at index **3**, corresponding to `[2, 6]`.

**Exercise 2.** For `n = 12`, `k = 5`, how many windows exist and how many slides occur after computing the first window?

**Answer:** there are `12 − 5 + 1 = 8` windows; after initialization there are `12 − 5 = 7` slides.

**Exercise 3.** Why does the sliding algorithm remain correct with negative numbers even though the window sum can rise or fall?

**Answer:** the algorithm essentially swaps the exact leaving and entering elements: `S(s + 1) = S(s) - a[s] + a[s + k]`. The formula does not depend on element signs, so it always yields the new window's sum.

**Exercise 4.** Consider `a = [-10, -3, -5]`, `k = 2`. What error happens if `best = 0` is initialized?

**Answer:** actual sums are `-13` and `-8`; the true maximum is **-8** at index `1`. Initializing to `0` returns the wrong answer because `0` is not the sum of any valid window.

**Exercise 5.** For `a = [4, 4, 1, 4]`, `k = 2`, why does distinct-value tracking require counting frequencies rather than keeping a set and deleting the leaving element?

**Answer:** the first window `[4, 4]` has two copies of `4`. Sliding to `[4, 1]` removes one `4` while another `4` remains inside. Deleting `4` from a set upon seeing a leaving `4` loses information about the remaining copy; a frequency map decrements `2` to `1` and keeps key `4`.

**Exercise 6.** When required to return **the sum of every window** on a large array, why can an algorithm take O(n) time yet O(n − k + 1) space?

**Answer:** each subsequent window needs only O(1) operations, yet `n − k + 1` results must be retained. Result storage cannot be counted as O(1) if the entire array of sums must be returned.

**Exercise 7.** Can per-window maximum element (not sum) be updated with the subtract/add sum formula?

**Answer:** No. When the maximum element leaves the window, you must know the next largest remaining element. A monotonic deque solves all length-`k` window maxima in O(n) time and O(k) space.

## Key Takeaways

A fixed-size sliding window always examines **exactly `k` contiguous elements**. Compute the first window, then step forward using **"subtract outgoing value, add incoming value"** for updatable statistics like sum; record results for both the first window and all subsequent windows. Accurate indexing, handling invalid `k`, the sum invariant, proper `best` initialization, and separating output space are what make a solution both correct and efficient.
