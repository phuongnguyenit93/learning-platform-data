# Variable-Size Sliding Window and Monotonic Conditions

## Learning Objectives

After this lesson, you will be able to:

1. Recognize when a **variable-size sliding window** can be used to process a contiguous segment in a sequence.
2. State precisely the **monotonic condition** that allows two pointers to move strictly forward while still finding all answers.
3. Design and prove three problem patterns: **longest valid subarray within a limit**, **shortest subarray meeting a threshold**, and **counting subarrays satisfying a constraint**.
4. Implement runnable Java 17+ solutions using window sums and frequency maps.
5. Distinguish **$O(n)$ overall time** from inner `while` loops; recognize when negative values or non-monotonic conditions cause the technique to fail.

## 1. What Is a Variable-Size Sliding Window?

Given a sequence $a[0], a[1], \ldots, a[n-1]$, a **window** is a contiguous segment $a[L..R]$, both ends inclusive, with length:

\[
\operatorname{length}(L,R)=R-L+1.
\]

We maintain two indices:

- `R` (right): expands the window by including one more element on the right.
- `L` (left): shrinks the window by dropping an element on the left.

For a non-empty window, index bounds are $0 \le L \le R < n$. We can also represent an **empty window** with $L = R + 1$, having length `0`. Auxiliary state typically includes `sum`, a `frequency map`, distinct element count, or statistics updatable when adding/removing one element.

Visualization:

```text
Sequence:  2   1   3   2   4   1
Index:     0   1   2   3   4   5
                  L       R
Window:          [3, 2, 4]
Expand:                        R moves right
Shrink:           L moves right, dropping the front element
```

The example above shows window $L=2, R=4$, sum $3+2+4=9$, length `3`. We **do not recompute the sum from scratch**: when bringing $a[R+1]$ in, add that value; when dropping $a[L]$, subtract that value. If each update takes $O(1)$, moving each pointer at most $n$ steps results in $O(n)$ total time.

**However, not every subarray problem works this way.** What decides applicability is whether the window condition is monotonic and whether state can be maintained accurately on expansion/shrinking.

### Three Common Query Types

| Desired output | Example | When a monotonic condition applies |
| --- | --- | --- |
| **Longest still valid** | Longest subarray with sum at most budget $B$ when elements are non-negative | Expand right; if violated, shrink from left until valid; update max length |
| **Shortest meeting threshold** | Shortest subarray with sum at least $S > 0$ when elements are non-negative | Expand until threshold is met; while valid, record answer and keep shrinking from left |
| **Count all valid subarrays** | Number of subarrays with at most $K$ distinct values | For each right end $R$, if valid starts form a contiguous suffix, add the number of valid starts directly |

A **contiguous subarray** (contiguous segment) is not an arbitrary subsequence or subset. For example, `[2, 4]` taken from non-adjacent positions in `[2, 1, 4]` is not a contiguous window.

## 2. What Exactly Does "Monotonic Condition" Mean?

Let $P(L, R)$ be the predicate "window $a[L..R]$ is valid." For a fixed right endpoint $R$, what we need is that changing $L$ in **one direction** flips validity in **one predictable direction**, and adding a new element on the right never makes previously discarded start positions necessary again for the problem being solved.

For example, suppose all $a[i] \ge 0$:

- When **increasing $R$**, the window sum is **non-decreasing**.
- When **increasing $L$** (dropping the left element), the window sum is **non-increasing**.

From this emerge two distinct forms of monotonicity:

**Form A: $P(L, R): \operatorname{sum}(L, R) \le B$ with $B \ge 0$.**

For fixed $R$, if the window starting at $L$ is valid, every window starting **later** (dropping more leading elements) is also valid. Valid start positions form a **suffix** of $\{0, 1, \ldots, R\}$:

```text
Start positions L for a fixed R:
0  1  2  3  4  5
X  X  X  ✓  ✓  ✓
         ^
         Smallest valid L
```

Thus we can advance `L` rightward until the window becomes valid; the remaining window is the **longest ending at $R$**. For counting, the number of non-empty valid windows ending at $R$ is $R - L + 1$.

**Form B: $P(L, R): \operatorname{sum}(L, R) \ge S$ with $S > 0$.**

For fixed $R$, once a window meets the threshold, extending it **leftward** (adding non-negative numbers) also meets the threshold. Valid start positions form a **prefix**:

```text
Start positions L for a fixed R:
0  1  2  3  4  5
✓  ✓  ✓  X  X  X
      ^
      Largest valid L, i.e., shortest window meeting threshold
```

We repeatedly record the candidate and shrink from the left **while still meeting the threshold**. The last valid window before dropping below the threshold is the shortest ending at $R$.

**Never use the same `while` condition for both problems.** For "longest not exceeding $B$", shrink when **invalid**. For "shortest reaching $S$", shrink while **valid** to search for an even shorter segment.

Monotonicity of the **window condition** does not require the input sequence to be sorted. For instance, `[2, 1, 3, 2, 4, 1]` is not sorted, yet because all elements are non-negative, the sum still changes monotonically when adding/removing at either end.

## 3. Pattern A — Longest Subarray Within a Sum Budget

**Problem:** given an array `a` of **non-negative** integers and a budget $B \ge 0$, find the maximum length of a **non-empty** contiguous subarray with sum $\le B$. If no non-empty subarray qualifies or the array is empty, return `0`.

This specification allows zero elements; the sum should use `long` to avoid overflow when adding many `int` values.

### Pseudocode

```text
LONGEST_AT_MOST(a, B):
    require: a is non-null; every a[i] >= 0; B >= 0
    L <- 0
    sum <- 0
    best <- 0

    for R <- 0 to n - 1:
        sum <- sum + a[R]             // expand right
        while sum > B:
            sum <- sum - a[L]         // drop old left element
            L <- L + 1
        best <- max(best, R - L + 1)  // now valid

    return best
```

### Execution Trace

With `a = [2, 1, 3, 2, 4, 1]` and $B = 7$:

| $R$ | Added element | Sum right after add | Left-shrink action | Valid window after shrink | Length | `best` |
| ---: | ---: | ---: | --- | --- | ---: | ---: |
| 0 | 2 | 2 | None | `[2]` | 1 | 1 |
| 1 | 1 | 3 | None | `[2, 1]` | 2 | 2 |
| 2 | 3 | 6 | None | `[2, 1, 3]` | 3 | 3 |
| 3 | 2 | 8 | Drop 2 | `[1, 3, 2]`, sum 6 | 3 | 3 |
| 4 | 4 | 10 | Drop 1 then drop 3 | `[2, 4]`, sum 6 | 2 | 3 |
| 5 | 1 | 7 | None | `[2, 4, 1]` | 3 | 3 |

**Answer: 3.** Windows of length `3` occur at multiple positions; the problem asks only for length, so no tie-breaking rule among equal-length windows is needed. If **positions** or **slice contents** were required, a tie-breaking rule such as picking the earliest window would have to be added.

### Why Is It Correct?

Invariant after the `while` loop ends for each $R$:

1. `sum` equals $a[L] + \cdots + a[R]$ (or `0` when the window is empty).
2. The current window satisfies sum $\le B$.
3. $L$ is the **smallest valid start position** for a segment ending at $R$.

Clause 3 can be proved by induction: at step $R - 1$, every start position smaller than $L$ already produced a sum exceeding $B$. Upon adding $a[R] \ge 0$, they still exceed $B$, so `L` never needs to move left. If the new sum exceeds $B$, advancing `L` discards invalid starts one by one; when it stops, the new position is the smallest valid start.

The earliest-starting valid window ending at $R$ is also the **longest** among them. Taking the maximum over all right endpoints $R$ therefore finds the global optimal length.

**When $B = 0$:** subarrays containing only zeros are still valid. For example, `[0, 0, 5]` gives `2`. Do not assume $B = 0$ automatically yields `0`.

## 4. Pattern B — Shortest Subarray Meeting a Sum Threshold

**Problem:** given an array `a` of non-negative integers and threshold $S > 0$, find the **minimum** length of a non-empty contiguous subarray with sum $\ge S$. If none exists, return `-1`.

The condition $S > 0$ guarantees that an empty window of sum `0` **does not meet the threshold**, ensuring the left-shrinking loop stops before moving past the current segment. If a use case allows $S \le 0$, define clearly whether empty windows are accepted and use an appropriate algorithm/contract.

### Pseudocode

```text
SHORTEST_AT_LEAST(a, S):
    require: a is non-null; every a[i] >= 0; S > 0
    L <- 0
    sum <- 0
    best <- +infinity

    for R <- 0 to n - 1:
        sum <- sum + a[R]

        while sum >= S:                       // window is currently valid
            best <- min(best, R - L + 1)       // record first
            sum <- sum - a[L]
            L <- L + 1                         // try a shorter window

    if best == +infinity:
        return -1
    return best
```

### Execution Trace

With `a = [2, 3, 1, 2, 4, 3]` and $S = 7$:

- At $R = 3$, window `[2, 3, 1, 2]` has sum `8`, length `4`. Record `4`, drop `2` leaving sum `6`, so stop shrinking.
- At $R = 4$, adding `4` gives `[3, 1, 2, 4]` sum `10`, length `4`. Drop `3` leaving `[1, 2, 4]` sum `7`, length `3`; record `3`. Drop `1` leaving sum `6`, stop.
- At $R = 5$, adding `3` gives `[2, 4, 3]` sum `9`, length `3`. Drop `2` leaving `[4, 3]` sum `7`, length **2**; record `2`. Drop `4` leaving sum `3`, stop.

Final result: **2**, corresponding to `[4, 3]`.

### Why Is It Correct?

For a fixed $R$, once the sum reaches $S$, dropping non-negative elements on the left either keeps the sum above the threshold or drops it below; once below, dropping more can never raise it back up. Hence the `while` loop examines valid windows ending at $R$ from longest to shortest, stopping right after the shortest valid window.

Valid subarrays ending earlier were already checked in earlier iterations; those ending later will be checked in their respective iterations. Any `L` discarded in earlier steps cannot produce a **shorter answer** by extending the right end: it was already part of a valid window ending earlier or already tested while shrinking. Thus the minimum across all recorded candidates is the global optimum.

Unlike Pattern A, shrinking **while the condition is true** is essential in Pattern B so the shortest window is not missed. Stopping immediately upon finding one qualifying window yields only a valid solution, with no optimality guarantee.

## 5. Pattern C — Counting Windows with at Most $K$ Distinct Values

**Problem:** given an arbitrary integer sequence (including negative numbers and duplicates) and $K \ge 0$, count the number of **non-empty contiguous subarrays** containing **at most $K$ distinct values**.

This does not depend on element signs. Maintain a frequency map `freq[value]` and the number of keys with positive counts:

- Add `a[R]`: increment that value's frequency.
- If there are more than $K$ distinct values, drop `a[L]` one by one from the map; remove the key when its count hits `0`.
- Once at most $K$ keys remain, every window starting at $L, L+1, \ldots, R$ is valid, because dropping elements cannot increase the number of distinct values.

For a fixed $R$, the number of valid windows ending at $R$ equals:

\[
R-L+1.
\]

Summing this across all $R$ counts every valid window **exactly once**, since every window has a unique ending index. Because the number of windows can reach $n(n+1)/2$, the answer should use `long`.

### Pseudocode

```text
COUNT_AT_MOST_K_DISTINCT(a, K):
    require: a is non-null; K >= 0
    L <- 0
    answer <- 0
    freq <- empty frequency map

    for R <- 0 to n - 1:
        increment freq[a[R]] by 1

        while number of keys in freq > K:
            decrement freq[a[L]] by 1
            if frequency becomes 0:
                remove key
            L <- L + 1

        answer <- answer + (R - L + 1)

    return answer
```

Example `a = [1, 2, 1, 2, 3]`, $K = 2$:

| $R$ | Added value | Longest valid window ending at $R$ | Added subarrays |
| ---: | ---: | --- | ---: |
| 0 | 1 | `[1]` | 1 |
| 1 | 2 | `[1, 2]` | 2 |
| 2 | 1 | `[1, 2, 1]` | 3 |
| 3 | 2 | `[1, 2, 1, 2]` | 4 |
| 4 | 3 | `[2, 3]` after shrinking left | 2 |

Total: $1+2+3+4+2=\boxed{12}$ subarrays with at most `2` distinct values.

**Counting exactly $K$ distinct values.** For $K \ge 1$:

\[
\operatorname{exactlyK}(a,K)
=\operatorname{atMostK}(a,K)
-\operatorname{atMostK}(a,K-1).
\]

Windows with at most $K - 1$ distinct values are a subset of windows with at most $K$ distinct values; subtraction leaves exactly those with $K$ distinct values. In the example, `atMost(2) = 12` and `atMost(1) = 5` (just the five single-element windows), so `exactly(2) = 7`.

When $K = 0$, no **non-empty** subarray has exactly `0` distinct values. We can define the answer for `0` as `0`; the program example below requires $K \ge 1$ for `exactlyKDistinct` so that the call with $K - 1$ stays in the valid domain. The frequency map still handles negative numbers because values act as **keys**, not summands.

### Critical Invariant When Using a Frequency Map

After each window update, every key in `freq` must have a positive count equal to its exact occurrence count in $a[L..R]$. Removing an element without decrementing, or leaving zero-count keys in the map, corrupts `freq.size()` and produces wrong counts.

The `atMost(K)` and `exactly(K)` techniques are not limited to "distinct values": they apply to other monotonic criteria **if** you prove valid windows are nested and state can be maintained as both pointers advance.

## 6. Java 17+ — All Three Patterns in One Program

The file **`SlidingWindowDemo.java`** below is a complete program that compiles and runs on Java 17 or later. The two **sum** methods enforce non-negative data, while the distinct-value counting method accepts negative numbers. The code does not modify the input array.

```java
import java.util.HashMap;
import java.util.Map;

public class SlidingWindowDemo {
    // Longest non-empty subarray whose sum is <= budget.
    // Requires non-negative elements and budget >= 0.
    static int longestSumAtMost(int[] a, long budget) {
        if (a == null || budget < 0) {
            throw new IllegalArgumentException(
                    "array must be non-null and budget >= 0");
        }

        int left = 0;
        int best = 0;
        long sum = 0;

        for (int right = 0; right < a.length; right++) {
            if (a[right] < 0) {
                throw new IllegalArgumentException(
                        "array must contain non-negative elements");
            }

            sum += a[right];

            while (sum > budget) {
                sum -= a[left];
                left++;
            }

            best = Math.max(best, right - left + 1);
        }

        return best;
    }

    // Shortest non-empty subarray whose sum is >= target.
    // Returns -1 if no such subarray exists.
    static int shortestSumAtLeast(int[] a, long target) {
        if (a == null || target <= 0) {
            throw new IllegalArgumentException(
                    "array must be non-null and target > 0");
        }

        int left = 0;
        int best = Integer.MAX_VALUE;
        long sum = 0;

        for (int right = 0; right < a.length; right++) {
            if (a[right] < 0) {
                throw new IllegalArgumentException(
                        "array must contain non-negative elements");
            }

            sum += a[right];

            while (sum >= target) {
                best = Math.min(best, right - left + 1);
                sum -= a[left];
                left++;
            }
        }

        return best == Integer.MAX_VALUE ? -1 : best;
    }

    // Count non-empty subarrays with at most k distinct values.
    static long atMostKDistinct(int[] a, int k) {
        if (a == null || k < 0) {
            throw new IllegalArgumentException(
                    "array must be non-null and k >= 0");
        }

        Map<Integer, Integer> freq = new HashMap<>();
        int left = 0;
        long answer = 0;

        for (int right = 0; right < a.length; right++) {
            freq.merge(a[right], 1, Integer::sum);

            while (freq.size() > k) {
                int value = a[left];
                int remaining = freq.get(value) - 1;

                if (remaining == 0) {
                    freq.remove(value);
                } else {
                    freq.put(value, remaining);
                }

                left++;
            }

            answer += right - left + 1L;
        }

        return answer;
    }

    // Count subarrays with exactly k distinct values (k >= 1).
    static long exactlyKDistinct(int[] a, int k) {
        if (a == null || k < 1) {
            throw new IllegalArgumentException(
                    "array must be non-null and k >= 1");
        }

        return atMostKDistinct(a, k)
                - atMostKDistinct(a, k - 1);
    }

    public static void main(String[] args) {
        int[] forLongest = {2, 1, 3, 2, 4, 1};
        int[] forShortest = {2, 3, 1, 2, 4, 3};
        int[] forDistinct = {1, 2, 1, 2, 3};

        System.out.println(
                "Longest sum <= 7: "
                + longestSumAtMost(forLongest, 7));
        System.out.println(
                "Shortest sum >= 7: "
                + shortestSumAtLeast(forShortest, 7));
        System.out.println(
                "At most 2 distinct: "
                + atMostKDistinct(forDistinct, 2));
        System.out.println(
                "Exactly 2 distinct: "
                + exactlyKDistinct(forDistinct, 2));
    }
}
```

Save with exact filename `SlidingWindowDemo.java`, then run:

```bash
javac SlidingWindowDemo.java
java SlidingWindowDemo
```

Expected exact output:

```text
Longest sum <= 7: 3
Shortest sum >= 7: 2
At most 2 distinct: 12
Exactly 2 distinct: 7
```

**Explanation of tricky points in the code:**

- `left` and `right` are monotonically advancing indices; not two nested loops scanning all pairs independently.
- In `longestSumAtMost`, update `best` only **after** the window has been shrunk back to valid.
- In `shortestSumAtLeast`, update `best` **before** dropping the left element and trying to shorten further.
- When budget $B \ge 0$ and all elements are non-negative, `longestSumAtMost` can shrink down to an empty window; at that point sum `0` does not exceed the budget, so the `while` loop stops and never reads out of bounds.
- With threshold $S > 0$, `shortestSumAtLeast` also stops shrinking once the window is empty: empty sum `0` is strictly less than $S$.
- `HashMap` must remove keys when frequency hits `0` so `freq.size()` accurately reflects the distinct value count.
- The `1L` literal in the count calculation forces `long` arithmetic for the result. Using `int` for the total subarray count can overflow for large $n$.
- Both sum methods verify non-negativity on the fly and throw an exception on invalid input. Pre-validating the entire array before the loop is also fine if separating validation from the algorithm.
- Using `long` for `sum` safely handles sums of many non-negative `int` values in feasible Java arrays without assuming the sum fits in `int`.

## 7. Why Is It Still $O(n)$ Despite Nested `while` Loops?

At first glance, a `while` loop inside a `for` loop may suggest $O(n^2)$ time. However, in this algorithm:

- `right` goes from `0` to $n - 1$, advancing $n$ times.
- `left` **never decreases** and each `while` iteration advances it by at least `1`; over the entire function it advances at most $n$ times.
- Each element enters the window at most once and leaves the window at most once.

Thus the total number of add/remove updates across the **entire sequence** is $O(n)$, even though a single `for` iteration may shrink multiple times. With constant-time sum updates, the two sum problems above have:

| Method | Time | Auxiliary space |
| --- | --- | --- |
| `longestSumAtMost` | $O(n)$ | $O(1)$ |
| `shortestSumAtLeast` | $O(n)$ | $O(1)$ |
| `atMostKDistinct` | Expected $O(n)$ assuming $O(1)$ average hash map ops | $O(\min(n, K+1))$ keys in map |
| `exactlyKDistinct` | Expected $O(n)$ from two calls to `atMostKDistinct` | $O(\min(n, K+1))$ keys |

The hash map analysis assumes $O(1)$ average-case lookup/update. If worst-case guarantees are needed regardless of hash quality or adversarial input, an alternative dictionary structure or implementation-specific bound must be considered; `HashMap` operations should not be assumed unconditionally $O(1)$ in every scenario.

Counting total pointer moves is a form of **amortized analysis** over the full sequence. Each `while` loop may run multiple steps, yet its total iterations cannot exceed how far `left` can move, namely $n$. That is why one cannot judge complexity as quadratic just from loop nesting.

## 8. When Does Monotonicity Break and Sliding Window Fail?

### 8.1. Sums with Negative Numbers: Entering Elements Can Decrease the Sum

When an array has negative numbers, increasing `R` can **decrease** the sum, and increasing `L` can **increase** the sum (by dropping a negative number). The two monotonic properties in Section 2 no longer hold.

**Counterexample for longest subarray with sum $\le B$.**

`a = [8, -4]`, $B = 5$. If `LONGEST_AT_MOST` is run without the non-negativity requirement:

1. Upon seeing `8`, sum `8 > 5`; the algorithm drops `8`, making the window empty.
2. Upon seeing `-4`, it only checks window `[-4]` of length `1`.
3. Yet `[8, -4]` has sum `4` $\le 5$ and length **2**.

The algorithm fails because it discarded start position `0` too early. When `-4` arrives, a previously invalid window **becomes valid**; a strictly advancing left pointer cannot recover discarded positions.

**Counterexample for shortest subarray with sum $\ge S$.**

`a = [1, -1, 5]`, $S = 5$. When element `5` arrives, the whole window has sum `5` and length `3`. The algorithm records `3` and drops `1`, lowering the sum to `4` and stopping. It misses `[5]` of length **1**, because reaching it requires dropping `-1` as well, which increases the sum back to `5`. That violates the monotonicity assumption.

**Alternative directions:** for shortest subarray with sum at least $S$ when elements may be negative, one technique is **prefix sums + monotonic deque**, which can achieve $O(n)$ when designed properly. For other conditions, different structures/methods are needed (prefix sums, binary searching the answer when applicable, trees, or index maps). Never apply sliding window mechanically without proving continuity/monotonicity.

### 8.2. Conditions Depending on Order or Non-Trivially Updatable History

For example, "subarrays with **exactly** $K$ distinct values" does not work by watching one window and shrinking until it hits $K$: shrinking can jump from $> K$ straight below $K$, or multiple valid starts can be skipped if only one window is counted. We solve **exact** counting via the difference of two **at most** counts ($K$ and $K - 1$), each of which obeys a suitable monotonic condition.

Similarly, conditions on ratios, averages, products (especially with zeros and negatives), or order-sensitive patterns must be verified individually. Two pointers do not automatically allow shrinking by dropping one element.

### 8.3. Do Not Confuse Two Concepts Containing the Word "Monotonic"

- **Monotonic window condition:** moving boundaries in a fixed direction guarantees valid starts form a contiguous region, allowing `left` to advance one-way.
- **Monotonic deque:** a data structure keeping elements or indices in sorted value order to query min/max or process prefix sums.

The two ideas can work together, but they are not synonymous. This lesson focuses on **monotonic conditions** and two pointers; using a deque requires its own invariants and analysis.

## 9. Checklist for Designing a Sliding Window Solution

Before coding, answer:

1. Is the **output** a length, position, value, a window, or a count of windows? Is non-emptiness required?
2. Must the **window** be contiguous? Can data contain negatives, zeros, duplicates, empty arrays, or `null`?
3. Is the **validity condition** genuinely monotonic under expansion/shrinking given the data assumptions?
4. For each `right`, do we want the **longest**, **shortest**, or **count of all** windows? That dictates shrinking when `invalid` vs. shrinking while `valid`.
5. What **state is maintained**: sum, frequencies, distinct count, min/max? Do add/remove update it accurately and fast enough?
6. What is the **invariant** after each shrink step? Why does `left` never need to move backward?
7. **Edge cases:** $n = 0$, $K = 0$, $B = 0$, $S \le 0$, no solution, tied lengths, threshold larger than total array sum?
8. **Numeric types and complexity:** does sum need `long`, does window count need `long`, what performance assumptions does a hash map make?
9. **Differential testing:** on small arrays, can we brute-force all $O(n^2)$ windows and compare results against the optimized method?

### Common Implementation Mistakes

- Updating `best` before shrinking the window back to valid in "longest within threshold".
- Shrinking only once with `if` instead of `while`; one new element can force dropping **multiple** left elements.
- In "shortest meeting threshold", failing to update the answer **before** shrinking, skipping the window that just became valid.
- Off-by-one error: writing $R - L$ instead of $R - L + 1$ when both ends are inclusive.
- Forgetting to delete keys with frequency `0`, causing distinct counts to be wrong.
- Passing negative values to non-negative sum logic, or passing $S \le 0$ into an algorithm assuming $S > 0$.
- Using `int` for sums or window counts that can exceed 32-bit integer limits.
- Confusing "count all windows" with "count only the longest window ending at `right`." When computing `atMost`, add $R - L + 1$, not `1`.
- Claiming $O(n^2)$ merely from seeing a `while` inside a `for`, overlooking that the two pointers advance at most $2n$ times combined.

## 10. Self-Check Exercises

**Exercise 1 — Longest.** With `a = [0, 0, 5, 0]` and $B = 0$, how long is the longest subarray with sum $\le B$? Why must zeros be allowed in the monotonicity argument?

**Exercise 2 — Shortest.** With `a = [2, 3, 1, 2, 4, 3]` and $S = 7$, list the updates to `best` at $R = 3, 4, 5$. What is the optimal result?

**Exercise 3 — Counting.** Given `a = [1, 2, 1, 2, 3]`, compute the number of subarrays with **at most** 2 distinct values, **at most** 1 distinct value, and **exactly** 2 distinct values.

**Exercise 4 — Counterexample.** Consider `a = [8, -4]` and $B = 5$. Explain why "shrink left whenever sum exceeds $B$" loses the optimal solution.

**Exercise 5 — Complexity.** In a program scanning an array of length $n$, why does the `while` loop inside `for` never cause `left` to increment more than $n$ times? If a hash frequency map is used, what assumption is required to state $O(n)$ expected time?

**Exercise 6 — Exact K.** Why can't you just write `while (distinct != K)` and increment a counter at each `right` to count subarrays with exactly $K$ distinct values? State how to transform the problem into two "at most" conditions.

### Suggested Answers

1. **2**, corresponding to `[0, 0]`. Adding/removing `0` leaves the sum unchanged and **does not break** non-decreasing/non-increasing monotonicity.
2. At $R = 3$, record `4`. At $R = 4$, try `4` then `3`. At $R = 5$, try `3` then `2`. Minimum is **2** with `[4, 3]`.
3. `atMost(2) = 12`, `atMost(1) = 5`, so `exactly(2) = 12 - 5 = 7`.
4. Element `8` is dropped immediately when alone; when `-4` arrives, `[8, -4]` has sum `4` and length `2`. Because the sum can drop when expanding right, discarding earlier starts is unsafe.
5. `left` only increases and remains within `0` to $n$; total increments are at most $n$. With `HashMap`, you must assume constant expected time for updates and lookups.
6. One `right` can have **multiple** left ends yielding exactly $K$ distinct values; `distinct != K` fails to count the entire valid range. Use `exactlyK = atMostK - atMost(K - 1)`.

## Key Takeaways

A variable-size sliding window is effective when **window validity is monotonic** and state can be updated on element insertion/removal. For **non-negative** numbers, **longest with sum $\le B$** shrinks from the left when **exceeding the limit**; **shortest with sum $\ge S > 0$** shrinks from the left while **meeting the threshold** to try shorter windows. When counting windows with **at most $K$ distinct values**, each right end contributes $R - L + 1$ windows. Linear time comes from each pointer moving strictly in one direction; when monotonicity is broken (such as by negative numbers), change the approach and re-prove correctness.
