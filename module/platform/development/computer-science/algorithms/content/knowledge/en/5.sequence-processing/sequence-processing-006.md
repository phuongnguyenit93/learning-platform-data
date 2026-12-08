# Same-Direction and Opposite-Direction Two Pointers

**Two pointers** is a technique that uses two positions to track the active portion of data, thereby reducing the number of combinations that must be tested. The two variables are often named `left` and `right`, though what matters is not the variable names but the **movement direction, invariant, and condition that permits discarding candidates**.

There are two main patterns in sequence processing:

1. **Same-direction:** both pointers advance from left to right. One pointer can expand the right end of a **sliding window** while the other shrinks the left end; or one pointer **reads** while the other **writes** results in-place.
2. **Opposite-direction:** one pointer starts at the left end and the other at the right end, then they move toward each other. This pattern is typically effective when the **sequence is already sorted** or has a symmetric comparison from both ends.

A solid two-pointer algorithm answers four questions: **what state is maintained; when is each pointer incremented/decremented; why is skipping positions safe; and how many times is each position visited?**

## 1. Visualizing Movement Directions

**Same-direction two pointers on a contiguous window:**

```text
Array:      [2, 3, 1, 2, 4, 3]
             ^        ^
            left     right

right increases →  add element to window
left increases  →  remove element from front of window
Active window is [left, right], both ends inclusive
```

The right end `right` expands the region that could contain an answer; the left end `left` advances only when there is justification to discard leading elements. Neither pointer revisits discarded positions.

**Opposite-direction two pointers in a sorted array:**

```text
Array:      [1, 2, 4, 6, 8, 11]
             ^              ^
            left           right

left increases  →
             ← right decreases
Current candidate interval: [left, right]
```

In this pattern, knowing that `a[left]` is the smallest value and `a[right]` is the largest value in the interval enables eliminating one endpoint after a single comparison.

**A same-direction read/write variant:**

```text
Sorted array: [1, 1, 2, 2, 3, 3]
                   → read
                  → write

read  = position of next element to inspect
write = next position available to write into the result prefix
```

`read` and `write` need not stay adjacent; `write` is not the start of a window. Distinguish these two same-direction variants before writing code.

## 2. Choosing a Pattern Based on Problem Structure

| Requirement | Common pattern | Precondition to check |
|---|---|---|
| Find shortest contiguous subarray with sum at least `target` | Same-direction, sliding window | Elements are **non-negative** in the solution below; `target > 0` |
| Maintain longest contiguous subarray satisfying an updatable bound | Same-direction, sliding window | A way to tell when the window is valid and shrinks safely |
| Remove duplicates in a sorted array, keeping one copy in-place | Same-direction, read/write | Array is **sorted non-decreasing** |
| Find two distinct indices summing to a target | Opposite-direction | Sequence is **sorted non-decreasing**, if using sum-based pointer movement |
| Compare symmetric array or palindrome | Opposite-direction | Two-end comparison rule is defined |
| Merge two sorted sequences | Two pointers advancing together, one per sequence | Both sequences sorted in the same order |

The phrase "two pointers" does not guarantee `O(n)` time in every problem: to obtain this bound, you must prove each pointer moves at most `O(n)` times total. If the input requires sorting first or the output contains `Θ(n²)` elements, those costs must be included.

## 3. Same-Direction with Sliding Window: Subarray Sum

**Problem.** Given an array `a` of **non-negative** integers and a target `target > 0`, find the minimum length of a **non-empty contiguous subarray** with sum `>= target`. If none exists, return `0`.

Example: `a = [2, 3, 1, 2, 4, 3]`, `target = 7`. The answer is `2` because the subarray `[4, 3]` has sum `7`.

Maintain window `[left, right]`, both inclusive, with `sum` holding the exact sum of current elements. Procedure:

1. Set `left = 0`, `sum = 0`, `best` = no answer yet.
2. Move `right` from `0` to `n - 1`, adding `a[right]` to `sum`.
3. While `sum >= target`, update `best = min(best, right - left + 1)`, subtract `a[left]` from `sum`, and increment `left`.
4. Once the sum is no longer sufficient, stop shrinking and continue expanding `right`.

| At `right` | New element | Subarrays meeting sum shrunk at this step | Best length |
|---:|---:|---|---:|
| 0 | 2 | None yet | None yet |
| 1 | 3 | None yet | None yet |
| 2 | 1 | None yet | None yet |
| 3 | 2 | `[2, 3, 1, 2]`, sum `8` | 4 |
| 4 | 4 | `[3, 1, 2, 4]` then `[1, 2, 4]` | 3 |
| 5 | 3 | `[2, 4, 3]` then `[4, 3]` | **2** |

### Invariant and Proof

Throughout the loop, `sum` always equals the sum of the current window. When adding an element on the right, the invariant holds because that exact element is added. When incrementing `left`, the exact removed element is subtracted.

Once the window reaches the target sum, shrinking from the left searches for shorter subarrays with the same right endpoint; hence `while` must be used, not just `if`. Once the sum drops **below** target, continuing to drop a **non-negative** leading value cannot raise the sum to reach target. We may stop shrinking and only advance the right end. Nor do discarded left positions ever need to be revisited: for larger right endpoints later, keeping an older left endpoint would only produce longer segments.

The non-negativity condition is critical. For `[1, -1, 5]` and `target = 5`, the optimal subarray is `[5]` of length `1`. The mechanical procedure above sees the length-3 subarray summing to `5`, drops `1` reducing the sum to `4` and stops, missing the chance to drop `-1` as well to uncover `[5]`. That is a **counterexample** to using a non-negative sum window with negative numbers. Problems with negative numbers may require prefix sums combined with a monotonic deque or another algorithm.

**Complexity:** `right` increments `n` times; `left` increments at most `n` times across the entire run. Since total pointer moves are bounded by `2n`, time is `O(n)` and auxiliary space is `O(1)`. A `while` loop inside a `for` loop **does not automatically mean `O(n²)`** because no element is removed twice.

## 4. Same-Direction via Read and Write Pointers

**Problem.** Given a non-decreasing sorted integer array, overwrite in-place so that the resulting prefix holds **one copy of each value**, preserving order, and return the prefix length.

Example:

```text
Initial:      [1, 1, 2, 2, 2, 3, 5, 5]
Processed:    [1, 2, 3, 5, ?, ?, ?, ?]
Length:       4
Valid prefix: [1, 2, 3, 5]
```

`?` marks slots outside the result; in memory they may still contain old values.

For a non-empty array, `a[0]` is always the first element to keep. Initialize `write = 1`, and scan `read` from `1` to the end:

- If `a[read] == a[write - 1]`, it duplicates the last kept value. Skip it.
- If `a[read] != a[write - 1]`, assign `a[write] = a[read]` and increment `write`.

**Invariant:** before each read step, prefix `a[0..write-1]` contains the exact distinct values seen so far and `write <= read`. Writing at `write` never overwrites an unread element because the write position never overtakes the read position. Because the input is sorted, all copies of the same value are adjacent; comparing against the last element in the prefix suffices to detect duplicates.

Both `read` and `write` only increase; the algorithm runs in `O(n)` time and `O(1)` auxiliary space. This is the same-direction **read/write** pattern, distinct from the sliding sum window in the previous section. The operation does not physically shrink the Java array; only `[0, write)` is guaranteed as the result.

If the array is **unsorted**, duplicate values may lie far apart; comparing only with the most recently kept element is no longer enough. In that case, adjust the approach or choose a different strategy.

## 5. Opposite-Direction: Finding a Pair with a Target Sum

**Problem.** Given a non-decreasing sorted array and `target`, find two **distinct indices** `i < j` such that `a[i] + a[j] == target`; return any such pair. If none exists, return `[-1, -1]`.

Example: `a = [1, 2, 4, 6, 8, 11]`, `target = 10`. One answer is `[1, 4]` since `2 + 8 = 10`.

Initialize `left = 0` and `right = n - 1`. While `left < right`:

- If the sum of both ends equals `target`: return the two indices.
- If the sum is **less than** `target`: increment `left` to replace the smaller value with one no smaller.
- If the sum is **greater than** `target`: decrement `right` to replace the larger value with one no larger.

### Why Is This Movement Correct?

Suppose `a[left] + a[right] < target`. Since the array is non-decreasing, every `j <= right` satisfies `a[left] + a[j] <= a[left] + a[right] < target`. Therefore, **no valid pair can use index `left` within the candidate interval**. The left end can be eliminated without losing an answer.

Conversely, if `a[left] + a[right] > target`, then every `i >= left` satisfies `a[i] + a[right] >= a[left] + a[right] > target`. No valid pair can use the right end; `right` can be decremented.

Invariant: **if a valid pair has not yet been found, at least one valid pair remains within `[left, right]`**. Each step eliminates an endpoint that cannot belong to a valid pair; when the pointers meet, no pair of distinct indices remains. Each pointer traverses at most `n` positions, so time is `O(n)` and auxiliary space is `O(1)`.

### Conditions and Edge Cases

- **Sequence must be appropriately ordered.** On unsorted `[1, 7, 3, 5]` with `target = 8`, the rule above could miss both `1 + 7` and `3 + 5`.
- **Negative numbers are completely valid** if the array is sorted, unlike the non-negativity requirement of the sum window in Section 3.
- Duplicate values can still form two distinct indices: `[5, 5]` with `target = 10` returns `[0, 1]`.
- Loop condition must be `left < right`, because `left == right` would reuse the same element twice.
- To avoid overflow when adding two `int` values, compute `long sum = (long) a[left] + a[right]`.
- If the problem asks for **all pairs** or counts pairs including duplicates, dedicated duplicate-handling logic is needed. A **single-pair** finder does not automatically return all solutions.
- If the input array is unsorted and **original indices** must be preserved, do not sort directly and return indices from the sorted array without mapping back to original positions.

## 6. Runnable Java 17+ Program

The program below implements all three analyzed problems: opposite-direction pair sum, same-direction read/write deduplication, and same-direction sliding window for minimum length. The methods assume non-`null` arrays; sorting preconditions are noted in comments; the window method checks for negative elements and positive target.

Save file with the exact name **`TwoPointersDemo.java`**:

```java
import java.util.Arrays;

public final class TwoPointersDemo {
    // Precondition: sorted is sorted in non-decreasing order.
    // Returns a pair of distinct indices or [-1, -1].
    static int[] pairSumSorted(int[] sorted, long target) {
        int left = 0;
        int right = sorted.length - 1;

        while (left < right) {
            long sum = (long) sorted[left] + sorted[right];
            if (sum == target) {
                return new int[] {left, right};
            }
            if (sum < target) {
                left++;
            } else {
                right--;
            }
        }
        return new int[] {-1, -1};
    }

    // Precondition: a is sorted in non-decreasing order.
    // Only the prefix a[0..write-1] is the valid result.
    static int uniqueSortedInPlace(int[] a) {
        if (a.length == 0) {
            return 0;
        }
        int write = 1;
        for (int read = 1; read < a.length; read++) {
            if (a[read] != a[write - 1]) {
                a[write] = a[read];
                write++;
            }
        }
        return write;
    }

    // Precondition: target > 0 and all elements of nums are non-negative.
    // Returns 0 if no non-empty contiguous subarray meets the sum.
    static int minLengthAtLeast(int[] nums, long target) {
        if (target <= 0) {
            throw new IllegalArgumentException("target must be positive");
        }
        int left = 0;
        int best = Integer.MAX_VALUE;
        long sum = 0;

        for (int right = 0; right < nums.length; right++) {
            if (nums[right] < 0) {
                throw new IllegalArgumentException(
                    "array must be non-negative"
                );
            }
            sum += nums[right];

            while (sum >= target) {
                best = Math.min(best, right - left + 1);
                sum -= nums[left];
                left++;
            }
        }
        return best == Integer.MAX_VALUE ? 0 : best;
    }

    public static void main(String[] args) {
        int[] sorted = {1, 2, 4, 6, 8, 11};
        System.out.println("Pair sum 10: "
            + Arrays.toString(pairSumSorted(sorted, 10)));
        System.out.println("Pair sum 100: "
            + Arrays.toString(pairSumSorted(sorted, 100)));

        int[] duplicates = {1, 1, 2, 2, 2, 3, 5, 5};
        int length = uniqueSortedInPlace(duplicates);
        System.out.println("Unique length: " + length);
        System.out.println("Unique prefix: "
            + Arrays.toString(Arrays.copyOf(duplicates, length)));

        int[] values = {2, 3, 1, 2, 4, 3};
        System.out.println("Min length >= 7: "
            + minLengthAtLeast(values, 7));
        System.out.println("Empty min length: "
            + minLengthAtLeast(new int[0], 7));
    }
}
```

Use JDK 17 or later to compile and run:

```bash
javac TwoPointersDemo.java
java TwoPointersDemo
```

Expected output:

```text
Pair sum 10: [1, 4]
Pair sum 100: [-1, -1]
Unique length: 4
Unique prefix: [1, 2, 3, 5]
Min length >= 7: 2
Empty min length: 0
```

Explanation: the pair at indices `1` and `4` is `2` and `8`, summing to `10`; for `100` there is no pair. The deduplicated prefix holds the four distinct values `1, 2, 3, 5`. Subarray `[4, 3]` has length `2` and sum `7`. An empty array has no qualifying non-empty contiguous subarray, so the method returns `0`.

Both the two-element sum and window sum use `long` to avoid `int` overflow. If a problem uses inputs wider than `int` or many `long` values that could overflow a `long` sum, safe value bounds must still be verified. Distinguish **indexed reading** (does not modify the array) from **in-place compaction** (`uniqueSortedInPlace` mutates the input array).

## 7. Proving Near-Linear Total Time

For an array of length `n`, all three problems above run in `O(n)` time if their **preconditions are satisfied**.

| Pattern | Core invariant | Movement bound | Time | Auxiliary space |
|---|---|---|---|---|
| Same-direction sliding window | `sum` is exact for window `[left, right]` | Each pointer increments at most `n` times | `O(n)` | `O(1)` |
| Same-direction read/write | Prefix `[0, write)` holds distinct kept values | `read` increments `n - 1` times; `write <= read` | `O(n)` | `O(1)` |
| Opposite-direction pair sum | If a valid pair exists, one remains in `[left, right]` | `left` only increases, `right` only decreases | `O(n)` | `O(1)` |

**Preconditions cannot be overlooked.** If the array must be sorted first to use opposite-direction search or deduplication, total time typically becomes `O(n log n)` for comparison sorting; auxiliary space and whether original indices are preserved depend on the sorting setup. For problems whose output is all valid pairs, the output size itself can be `Θ(n²)`, so outputting everything in `O(n)` is impossible.

### Same-Direction Two Pointers on Two Sequences

A related application is **merging two sorted arrays** using `i` pointing into array `A` and `j` pointing into array `B`. Compare the two unprocessed head elements; emit the smaller one and advance its index. If the arrays have lengths `n` and `m`, both indices only advance and total time is `O(n + m)`. This shares the same mindset of avoiding redundant comparisons via ordering, even though the two pointers do not bound a single window in one array.

## 8. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using opposite-direction pair sum on an unsorted sequence | Discards the wrong endpoint and misses valid pairs | Verify/sort data or use another method |
| Using non-negative sum window when negative values exist | Discards or retains wrong elements, missing optimal subarrays | Prove monotonicity or switch algorithms |
| Using `if` instead of `while` when window sum meets target | Fails to try shorter windows with the same right endpoint | Shrink with `while` while still satisfied |
| Using `left <= right` when finding two distinct indices | Can count the same element twice | Use `left < right` |
| Mixing `[left, right]` and `[left, right)` | Off-by-one errors in length or subtracting sums | Pick one convention and stick to it |
| Comparing against `a[write]` when `write` is the next write slot | Compares against a slot outside the result prefix | Compare against `a[write - 1]` |
| Returning the entire array after in-place compaction | Tail still holds stale data, not part of result | Use only the prefix of length `write` |
| Forgetting empty or single-element arrays | Out-of-bounds access or collapsing two indices into one | Check boundaries or choose loop conditions that handle them |
| Adding two `int` values without widening | Overflow corrupts comparison with `target` | Use `(long) a[left] + a[right]` |
| Seeing `while` inside `for` and concluding `O(n²)` | Misjudges time complexity | Count total pointer advances across the entire algorithm |

## 9. Practice Exercises

**Exercise 1 — Opposite-direction.** Given sorted sequence `[-5, -1, 0, 4, 7, 10]` and `target = 9`, trace every change to `left`/`right` and explain why one endpoint can be discarded.

*Answer:* `-5 + 10 = 5 < 9`, so increment `left`; next `-1 + 10 = 9`, so return `[1, 5]`. Elements at discarded left endpoints cannot combine with any remaining element on the right to reach `9`.

**Exercise 2 — Same-direction window.** Given `a = [1, 2, 1, 1, 3]` and `target = 4`, what is the shortest length of a non-empty contiguous subarray with sum ≥ `4`?

*Answer:* `2`, e.g., the last two elements `[1, 3]`; no single element reaches `4`.

**Exercise 3 — Read/write.** Compact sorted array `[2, 2, 2, 3, 3, 5, 5, 5, 9]` in-place. Find `write` at termination and the valid prefix.

*Answer:* `write = 4`; prefix `[2, 3, 5, 9]`.

**Exercise 4 — Counterexample.** Explain why `a = [1, -1, 5]`, `target = 5` makes a sliding window designed for non-negative arrays return the wrong answer.

*Answer:* when the three-element segment reaches sum `5`, dropping `1` reduces the sum to `4` and the shrinking loop stops; dropping `-1` next would raise the sum back to `5`, revealing `[5]` of length `1`.

**Exercise 5 — Returning original indices.** An unsorted array requires finding two values summing to a target and returning their original indices. State two strategies and their costs.

*Hint:* use a hash map to look up complements in `O(n)` expected time with `O(n)` auxiliary space; or sort an array of `(value, originalIndex)` pairs and scan with opposite-direction pointers, typically `O(n log n)` total time. Do not equate post-sort indices with original indices.

## Key Takeaways

**Two pointers is a way to use invariants to provably eliminate unnecessary candidates.** For **same-direction**, think of expanding/shrinking windows or read/write prefixes; for **opposite-direction**, look for reasons based on order or symmetry to discard the left or right end. Always ask: does the data need to be sorted; do element signs break monotonicity; how are index bounds defined; why are no solutions missed; and what is the total number of pointer advances?
