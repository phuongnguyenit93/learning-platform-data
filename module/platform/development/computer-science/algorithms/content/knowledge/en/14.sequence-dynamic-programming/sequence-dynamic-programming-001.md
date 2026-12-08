# Longest Increasing Subsequence and the Non-Decreasing Variant

**Longest Increasing Subsequence (LIS)** and **Longest Non-Decreasing Subsequence (LNDS)** are two classic problems in **sequence dynamic programming**. They are alike in how they select a **subsequence** by keeping a subset of elements in their **original index order**; the decisive difference lies in how they handle **two equal values**:

- **LIS – strictly increasing:** each subsequent element must be **greater than** the previous element, `a[i_1] < a[i_2] < ... < a[i_L]`.
- **LNDS – non-decreasing:** each subsequent element can be **equal to or greater than** the previous element, `a[i_1] <= a[i_2] <= ... <= a[i_L]`.

The chosen indices always satisfy `0 <= i_1 < i_2 < ... < i_L < n`. The indices do not need to be contiguous. We usually look for the **maximum length L**; many problems also ask to output **a subsequence achieving that length** or its **original indices**.

This lesson builds two solutions: an easy-to-understand **O(n²)** dynamic programming approach with a clear recurrence; and an **O(n log n) `tails` + binary search** technique when n is large. With both approaches, we can store **predecessor pointers** to reconstruct a solution. The difference between **lower bound** and **upper bound** is the key focus so as not to confuse LIS and LNDS.

## 1. Subsequence vs. Subarray, and "Increasing" vs. "Non-Decreasing"

A **subsequence** is formed by arbitrarily deleting some elements without **changing the order of the remaining elements**. A **subarray/subsegment** must consist of **contiguous** positions. LIS and LNDS are about **subsequences**, not the longest contiguous segment.

Example:

```text
a = [3, 1, 2, 2, 4, 3, 5]
i =  0  1  2  3  4  5  6

An LIS:  indices [1, 3, 5, 6] -> values [1, 2, 3, 5], L = 4.
An LNDS: indices [1, 2, 3, 5, 6] -> [1, 2, 2, 3, 5], L = 5.

LIS cannot take two consecutive 2s because 2 < 2 is false.
LNDS can take both because 2 <= 2 is true.
```

There can be **multiple** optimal subsequences. For instance, an LIS in the example could be `[1,2,4,5]` or `[1,2,3,5]`, both of length 4. If the problem does not specify a secondary criterion, returning **any one** valid optimal subsequence is correct.

### Small cases showing the difference

| Input | LIS Length | LNDS Length | Explanation |
| --- | ---: | ---: | --- |
| `[]` | 0 | 0 | No elements |
| `[7]` | 1 | 1 | Single element |
| `[2,2,2,2]` | 1 | 4 | LIS cannot use two equal copies; LNDS can use all of them |
| `[1,2,3,4]` | 4 | 4 | Already strictly increasing |
| `[4,3,2,1]` | 1 | 1 | Every later element is smaller |
| `[1,1,2,2]` | 2 | 4 | LIS takes only one 1 and one 2 |
| `[-3,-1,0,2]` | 4 | 4 | Negative numbers are compared normally |

**The definition of "longest"** here is **the most elements**, not the largest sum of values. A subsequence may contain negative numbers and 0; do not assume the result is a sequence of positive numbers.

## 2. Why is this a dynamic programming problem?

If we want to choose a subsequence ending at element `a[i]`, the element before it (if any) must be at some position `j < i` and satisfy the increasing rule. A longest subsequence ending at i can be formed by taking **a longest subsequence ending at j** and appending `a[i]`.

This is **optimal substructure**: if the prefix subsequence before i were not the longest among those ending at j, replacing it with a longer one at j would still produce a valid subsequence ending at i and improve the result, contradicting optimality.

The dependency relation only goes from smaller indices to larger indices, so we can compute values for i in the order `0,1,...,n−1`. Keep firmly in mind:

- DP here chooses **elements of the array** in index order.
- It does not sort the input array.
- Selecting an element may skip many elements in between.
- The DP value is a **length**, not the numerical value of the element.

## 3. O(n²) Solution: DP ending at each position

Definition:

```text
dp[i] = length of the longest increasing (or non-decreasing)
        subsequence whose last element is a[i].
```

For every i, we can at least choose `a[i]` alone, so `dp[i] >= 1` and we initialize `dp[i]=1`.

**Strict LIS:**

```text
dp[i] = 1 + max(dp[j]) for all j < i with a[j] < a[i]
dp[i] = 1 if no such j exists.
Answer = max(dp[i]); for n=0, answer = 0.
```

**Non-decreasing LNDS:**

```text
dp[i] = 1 + max(dp[j]) for all j < i with a[j] <= a[i]
dp[i] = 1 if no such j exists.
```

They differ by only **one comparison operator**: LIS uses `<`, LNDS uses `<=`. Replacing `<` with `<=` in LIS allows equal elements to follow each other and gives the answer to a **different problem**.

### Illustration on the same data

With `a=[3,1,2,2,4,3,5]`:

| i | a[i] | LIS `dp[i]` | LNDS `dp[i]` | Short reason |
| ---: | ---: | ---: | ---: | --- |
| 0 | 3 | 1 | 1 | Start of sequence |
| 1 | 1 | 1 | 1 | No suitable smaller/equal earlier element |
| 2 | 2 | 2 | 2 | Appended after 1 |
| 3 | 2 | 2 | 3 | LNDS appends equal 2; LIS cannot |
| 4 | 4 | 3 | 4 | Appended after sequence ending at 2 |
| 5 | 3 | 3 | 4 | Appended after 2; LNDS can use both 2s |
| 6 | 5 | 4 | 5 | Appends to the longest earlier subsequence |

The answers are **LIS=4** and **LNDS=5**. Do not take `dp[n−1]` as the answer in all cases: an optimal subsequence can end at **any position**, for example `[1,2,3,0]` has an LIS of length 3 ending at element 3, not at 0 at the end of the array.

### Storing the path to reconstruct the subsequence

Use an extra `parent[i]` storing the index j before i that produced the best `dp[i]`; default to -1 when `a[i]` stands alone. When improving `dp[i]` via `dp[j]+1`, set `parent[i]=j`.

After finishing the computation:

1. Pick the index `bestEnd` with the largest `dp[bestEnd]`.
2. Start at `bestEnd` and follow `parent` backwards until -1.
3. Reverse the list of indices to get the order of appearance from left to right.

**Upgrade condition:** Use `dp[j]+1 > dp[i]` to update only when finding a **strictly longer** solution. On a tie, keeping the earlier choice yields a deterministic result for the traversal order, though it is not guaranteed to be the lexicographically smallest optimal subsequence.

### Quadratic DP pseudocode

```text
QUADRATIC-MONOTONE-SUBSEQUENCE(a, allowEqual):
    n = length(a)
    dp = array(n, fill=1)
    parent = array(n, fill=-1)
    bestLength = 0
    bestEnd = -1

    for i = 0 .. n-1:
        for j = 0 .. i-1:
            ok = allowEqual ? (a[j] <= a[i]) : (a[j] < a[i])
            if ok and dp[j] + 1 > dp[i]:
                dp[i] = dp[j] + 1
                parent[i] = j
        if dp[i] > bestLength:
            bestLength = dp[i]
            bestEnd = i

    reconstruct indices from bestEnd using parent
    return bestLength and one valid subsequence
```

**Cost:** The total number of pair checks is `0+1+...+(n−1)=n(n−1)/2`, which is **Θ(n²)** time in the two-loop version, and the two arrays `dp`/`parent` of length n take **O(n)** auxiliary memory. Reconstruction takes O(L) time and O(L) memory to hold the solution of length L.

## 4. Proof of correctness of quadratic DP

**Proposition:** After finishing iteration i, `dp[i]` is the maximum length of all valid subsequences **ending at i**.

**Base case:** For i=0, there is only the sequence `[a[0]]`, so `dp[0]=1`.

**Inductive step:** Assume `dp[j]` is correct for all j<i. A valid subsequence ending at i either contains only the single element `a[i]`, or has its penultimate element at some index j<i. In that case, the value `a[j]` must be `<a[i]` for LIS or `≤a[i]` for LNDS. By the inductive hypothesis, the prefix subsequence ending at j has length at most `dp[j]`. Hence every sequence ending at i has length at most `1+max dp[j]` over valid j. Conversely, appending `a[i]` to an optimal sequence ending at a valid j creates a sequence of length equal to that expression. Therefore, the formula achieves **exact optimality**.

Taking the max over all i covers every non-empty subsequence, since any subsequence has a last element. For n=0, the answer is 0 by definition.

**Correctness of reconstruction:** Each `parent[i]` is `<i`, satisfies the value comparison condition, and was recorded when increasing `dp[i]`. Following `parent` produces a **strictly decreasing** sequence of indices when going backwards, so it terminates; reversing the sequence yields a subsequence with increasing indices and values obeying the rule. The number of nodes along `parent` is `dp[bestEnd]`.

## 5. From O(n²) down to O(n log n): the "best tail" idea

Quadratic DP inspects every j before i. To go faster, we do not keep all ending choices for each length level, but instead keep one representative value:

```text
tails[L-1] = the smallest possible ending value
             among valid subsequences of length L
             formed from the processed prefix.
```

A subsequence of the same length with a **smaller last element** is **no worse for future extensions**:

- For LIS, any value x that can follow a larger ending element can also follow a smaller ending element, since both satisfy `tail < x`.
- For LNDS, the same logic uses `tail <= x`.

Thus we can keep **a single smallest tail value for each length**, rather than keeping every subsequence of the same length.

**Extremely important note:** The `tails` array is **not necessarily an actual subsequence of the input**, because the tail elements belong to **different** candidate subsequences. It is a table describing the **best ending bounds**, not the result path. To reconstruct a subsequence, we must additionally store indices and predecessors.

### Maintaining tails element by element

Traverse `a` from left to right. For the current element x:

1. Find the appropriate position `pos` in `tails` using binary search.
2. If `pos` is already within `tails`, replace `tails[pos]=x` (x yields a better or equal ending element for length `pos+1`).
3. If `pos==length`, append x to the end of `tails`, increasing the maximum length by 1.
4. Repeat until the end.

At every point, **`length` = number of tails currently tracked = maximum length of a subsequence found in the prefix**.

Do not sort the input; each element is used **at most once in original order**, and appending x builds on a valid subsequence in the already-examined prefix.

## 6. Lower bound for LIS, upper bound for LNDS

Both problems use the same `tails` table but **differ in the search criterion for the position**.

### Strict LIS: find the first element ≥ x

We need a subsequence of length L whose last element is **< x** so we can append x and reach length L+1. Because `tails` is strictly increasing in LIS, the position to update is:

```text
pos = lower_bound(tails, x)
    = smallest index with tails[pos] >= x;
      if none exists, pos = length.
```

Therefore, when x **equals** a value in `tails`, x **replaces** that tail and **must not increase the length**.

Example:

```text
a = [2, 2, 2]
LIS strict:

x=2 -> tails=[2], length=1
x=2 -> replace tails[0]=2, length=1
x=2 -> replace tails[0]=2, length=1
Answer LIS=1.
```

In a hand-written binary search, we maintain the condition:

```java
// For LIS: shift left past every tail < x.
if (tails[mid] < x) {
    left = mid + 1;
} else {
    right = mid;
}
```

### Non-decreasing LNDS: find the first element > x

For LNDS, x can follow a last element **≤ x**, because equal values are allowed adjacently. The position to update is:

```text
pos = upper_bound(tails, x)
    = smallest index with tails[pos] > x;
      if none exists, pos = length.
```

Thus if x **equals** the current last value, x can **extend the sequence by one element**.

```text
a = [2, 2, 2]
LNDS nondecreasing:

x=2 -> tails=[2], length=1
x=2 -> tails=[2,2], length=2
x=2 -> tails=[2,2,2], length=3
Answer LNDS=3.
```

The corresponding binary search:

```java
// For LNDS: shift left past every tail <= x.
if (tails[mid] <= x) {
    left = mid + 1;
} else {
    right = mid;
}
```

| Problem | Relation between consecutive elements | Search position in tails | Property of tails |
| --- | --- | --- | --- |
| LIS | Previous **<** next | **lower_bound:** first **≥ x** | Strictly increasing |
| LNDS | Previous **≤** next | **upper_bound:** first **> x** | Non-decreasing |

**Avoid false shortcuts:** Do not just say "both problems use the same binary search" without checking the comparison operator. Changing a single `<` to `<=` inside the binary search loop completely alters how equal duplicates are handled.

## 7. Tracing tails on an example

With `a=[3,1,2,2,4,3,5]`:

| i | x | tails after processing x – LIS | tails after processing x – LNDS |
| ---: | ---: | --- | --- |
| 0 | 3 | [3] | [3] |
| 1 | 1 | [1] | [1] |
| 2 | 2 | [1,2] | [1,2] |
| 3 | 2 | [1,2] | [1,2,2] |
| 4 | 4 | [1,2,4] | [1,2,2,4] |
| 5 | 3 | [1,2,3] | [1,2,2,3] |
| 6 | 5 | [1,2,3,5] | [1,2,2,3,5] |

Hence `length=4` for LIS and `length=5` for LNDS.

### Tails is not the result sequence

For example `a=[1,6,2,3,4,0]` with LIS:

```text
After 1,6,2,3,4: tails=[1,2,3,4]
After 0:         tails=[0,2,3,4]
```

The final `tails` array `[0,2,3,4]` **is not a subsequence of the input**: the 0 appears **after** 2, 3, 4. The length 4 is still right because the subsequence `[1,2,3,4]` exists. To print an actual subsequence, taking `tails` directly is wrong; **index reconstruction** is required.

## 8. O(n log n) Reconstruction: tailsIndex and parent

Instead of storing only the value `tails[L−1]`, we store:

- `tailsIndex[L−1]`: the index of the element having the smallest tail value for length L.
- `parent[i]`: the index of the element immediately before i in **a valid subsequence** ending at i with the length assigned to i when processed.

At the step processing `a[i]=x`, after finding `pos` via binary search:

1. If `pos>0`, set `parent[i] = tailsIndex[pos−1]` (before overwriting the tail at position `pos`). If `pos=0`, `parent[i]=-1`.
2. Set `tailsIndex[pos] = i` to record the new candidate tail.
3. If `pos` equals the current `length`, increment `length`.

Finally, take the index `tailsIndex[length−1]` and trace `parent` backwards until -1, then reverse the indices. The recovered subsequence has **exactly `length` elements**, increasing indices, and values satisfying the required relation.

**Why does `parent` remain valid even if `tailsIndex` changes later?** When processing i, `parent[i]` points to **an index in the already-processed prefix** that formed a sequence of length `pos`. Later the `tailsIndex` table may change its representative endpoint, but **`parent[i]` still points to the actual historical element**, not to a logical slot in `tails`. Therefore, the `parent` chain preserves a valid subsequence.

**Tie-breaking rule:** When values are equal in LIS, the simple implementation may replace `tailsIndex` with a later-occurring index. This still gives the right length and a valid solution, though it may change **which indices are chosen**. If the problem asks for the lexicographically smallest solution or prefers earliest indices, you must design and prove a dedicated tie-breaking policy. Do not assume that property from the standard algorithm.

### Shared n log n pseudocode

```text
FAST-MONOTONE-SUBSEQUENCE(a, allowEqual):
    tailsIndex = array(n)
    parent = array(n, fill=-1)
    length = 0

    for i = 0 .. n-1:
        x = a[i]
        left = 0
        right = length

        while left < right:
            mid = left + (right-left)/2
            tail = a[tailsIndex[mid]]

            if allowEqual ? (tail <= x) : (tail < x):
                left = mid + 1
            else:
                right = mid

        pos = left
        if pos > 0:
            parent[i] = tailsIndex[pos-1]
        tailsIndex[pos] = i
        if pos == length:
            length++

    reconstruct from tailsIndex[length-1] using parent
    return length and one valid subsequence
```

Do not access `tailsIndex[length−1]` if n=0; when `length=0`, return an empty sequence immediately.

## 9. Proof of the tails + binary search algorithm

Let `bestTail[L]` be the **smallest possible ending value** of a valid subsequence of length L in the processed prefix. A standard correctness proof maintains the invariant:

1. For every `1<=L<=length`, there exists a valid subsequence of length L ending at `bestTail[L]`.
2. No valid subsequence of length L ends with a value **smaller than** `bestTail[L]`.
3. `length` equals the maximum length in the prefix.
4. The sequence of `bestTail` values is strictly increasing for LIS, and non-decreasing for LNDS.

**Initialization:** With no elements processed, `length=0`, and all conditions hold vacuously.

**Maintenance when reading x:** Find `pos`, the number of tails that allow appending x:

- LIS: tails smaller than x are at positions before `lower_bound`.
- LNDS: tails smaller than or equal to x are at positions before `upper_bound`.

Hence we can append x to a sequence of length `pos` (if `pos>0`), producing a sequence of length `pos+1`. For that length, x is **no larger than** the tail currently stored at `pos` (if `pos` already existed); replacing the tail with x preserves or improves extendability. If `pos==length`, we have just created a sequence of new length `length+1`.

**Why is no longer sequence missed?** Every valid subsequence ending at x must have a prefix ending with a value `<x` or `<=x` depending on the problem. If there existed a prefix subsequence longer than `pos` with a valid ending value, the stored minimum tail for that length would also be valid, contradicting that `pos` is the first position that no longer qualifies. Therefore `pos+1` is the largest length attachable to x; this update is valid for every x.

**Termination:** After scanning the entire array, `length` is the optimal length. Each `parent` pointer was created using sequences with indices smaller than i, so reconstruction produces a real subsequence in proper chronological order.

**Cost:** There are n iterations; each finds the position in `tails` of length ≤n using **O(log n)** comparisons and updates in O(1). Total time is **O(n log n)**; the three arrays storing indices/parents/result take **O(n)** memory. If only the length is needed, `parent` is unnecessary and only tail values are needed; worst-case memory is still O(n).

### Does every input take Θ(n log n)?

The standard code runs n iterations and binary searches over the current `length`, so the upper bound is O(n log n); for some sequences, `length` stays small and searches are very short. On an array of all equal values, LIS has `length=1`, so each search is nearly O(1); LNDS has `length` growing linearly and binary searches can take O(log n). When describing this algorithm, use the **general upper bound** O(n log n), rather than claiming every iteration takes exactly log n comparisons.

## 10. Complete Java 17+ Program

The program provides:

- `quadratic(a, allowEqual)`: O(n²) DP, stores `parent`, returns one optimal subsequence.
- `fast(a, allowEqual)`: O(n log n) `tailsIndex` + binary search, stores `parent` for reconstruction.
- `Result(length, indices, values)`: length, indices in the original array, and corresponding values.
- `validSubsequence`: checks increasing indices, values matching the input, and `<` or `<=` relation.
- `show`: runs both algorithms on the same input, cross-checks **length**, and validates the reconstructed subsequences. The two algorithms **do not have to return the same index set**, as multiple optimal solutions may exist.

The code only reads the input array and **never sorts or modifies the input**. For extreme integers, it uses direct comparisons rather than subtracting two numbers, which could overflow.

Save file **`LongestMonotoneSubsequence.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class LongestMonotoneSubsequence {
    record Result(int length, int[] indices, int[] values) {}

    // Trace parent backwards from the last element to the start.
    private static Result restore(
            int[] a, int endIndex, int[] parent, int length) {
        int[] indices = new int[length];
        int[] values = new int[length];
        for (int p = length - 1; p >= 0; p--) {
            indices[p] = endIndex;
            values[p] = a[endIndex];
            endIndex = parent[endIndex];
        }
        return new Result(length, indices, values);
    }

    // O(n^2): dp[i] = best length ending at i.
    static Result quadratic(int[] a, boolean allowEqual) {
        Objects.requireNonNull(a, "input must not be null");
        if (a.length == 0) {
            return new Result(0, new int[0], new int[0]);
        }

        int n = a.length;
        int[] dp = new int[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        int bestLength = 0;
        int bestEnd = -1;

        for (int i = 0; i < n; i++) {
            dp[i] = 1;
            for (int j = 0; j < i; j++) {
                boolean canFollow = allowEqual
                        ? a[j] <= a[i]
                        : a[j] < a[i];
                if (canFollow && dp[j] + 1 > dp[i]) {
                    dp[i] = dp[j] + 1;
                    parent[i] = j;
                }
            }
            if (dp[i] > bestLength) {
                bestLength = dp[i];
                bestEnd = i;
            }
        }
        return restore(a, bestEnd, parent, bestLength);
    }

    // O(n log n): tailsIndex[L-1] is the index
    // of the smallest tail for a subsequence of length L.
    static Result fast(int[] a, boolean allowEqual) {
        Objects.requireNonNull(a, "input must not be null");
        int n = a.length;
        if (n == 0) {
            return new Result(0, new int[0], new int[0]);
        }

        int[] tailsIndex = new int[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        int length = 0;

        for (int i = 0; i < n; i++) {
            int left = 0;
            int right = length;

            while (left < right) {
                int mid = left + (right - left) / 2;
                int tail = a[tailsIndex[mid]];

                // LIS: lower_bound (tail >= x).
                // LNDS: upper_bound (tail > x).
                boolean moveRight = allowEqual
                        ? tail <= a[i]
                        : tail < a[i];
                if (moveRight) {
                    left = mid + 1;
                } else {
                    right = mid;
                }
            }

            int pos = left;
            if (pos > 0) {
                parent[i] = tailsIndex[pos - 1];
            }
            tailsIndex[pos] = i;
            if (pos == length) {
                length++;
            }
        }
        return restore(a, tailsIndex[length - 1], parent, length);
    }

    static boolean validSubsequence(
            int[] a, Result result, boolean allowEqual) {
        if (result.length() != result.indices().length
                || result.length() != result.values().length) {
            return false;
        }
        int previousIndex = -1;
        int previousValue = 0;

        for (int p = 0; p < result.length(); p++) {
            int idx = result.indices()[p];
            int value = result.values()[p];
            if (idx <= previousIndex || idx < 0
                    || idx >= a.length || a[idx] != value) {
                return false;
            }
            if (p > 0) {
                boolean ok = allowEqual
                        ? previousValue <= value
                        : previousValue < value;
                if (!ok) {
                    return false;
                }
            }
            previousIndex = idx;
            previousValue = value;
        }
        return true;
    }

    static void show(String name, int[] input) {
        Result lis = fast(input, false);
        Result lnds = fast(input, true);
        Result lisSlow = quadratic(input, false);
        Result lndsSlow = quadratic(input, true);

        if (lis.length() != lisSlow.length()
                || lnds.length() != lndsSlow.length()
                || !validSubsequence(input, lis, false)
                || !validSubsequence(input, lnds, true)
                || !validSubsequence(input, lisSlow, false)
                || !validSubsequence(input, lndsSlow, true)) {
            throw new AssertionError(
                    "DP and binary search results disagree");
        }

        System.out.println(name + " LIS: length=" + lis.length()
                + ", indices=" + Arrays.toString(lis.indices())
                + ", values=" + Arrays.toString(lis.values()));
        System.out.println(name + " LNDS: length=" + lnds.length()
                + ", indices=" + Arrays.toString(lnds.indices())
                + ", values=" + Arrays.toString(lnds.values()));
    }

    public static void main(String[] args) {
        show("Example", new int[]{3, 1, 2, 2, 4, 3, 5});
        show("Duplicates", new int[]{2, 2, 2, 2});
        show("Decreasing", new int[]{9, 7, 5, 3});
        show("Increasing", new int[]{-3, -1, 0, 2});
        show("Extremes", new int[]{
                Integer.MAX_VALUE, Integer.MIN_VALUE,
                Integer.MIN_VALUE, 0, Integer.MAX_VALUE
        });
        show("Negatives", new int[]{-1, -3, -2, -2, 0});
        show("Empty", new int[0]);
        show("Single", new int[]{42});
        show("Mixed", new int[]{0, 0, 1, 0, 1});
    }
}
```

Compile/run commands with JDK 17 or later:

```bash
javac LongestMonotoneSubsequence.java
java LongestMonotoneSubsequence
```

**Exact stdout:**

```text
Example LIS: length=4, indices=[1, 3, 5, 6], values=[1, 2, 3, 5]
Example LNDS: length=5, indices=[1, 2, 3, 5, 6], values=[1, 2, 2, 3, 5]
Duplicates LIS: length=1, indices=[3], values=[2]
Duplicates LNDS: length=4, indices=[0, 1, 2, 3], values=[2, 2, 2, 2]
Decreasing LIS: length=1, indices=[3], values=[3]
Decreasing LNDS: length=1, indices=[3], values=[3]
Increasing LIS: length=4, indices=[0, 1, 2, 3], values=[-3, -1, 0, 2]
Increasing LNDS: length=4, indices=[0, 1, 2, 3], values=[-3, -1, 0, 2]
Extremes LIS: length=3, indices=[2, 3, 4], values=[-2147483648, 0, 2147483647]
Extremes LNDS: length=4, indices=[1, 2, 3, 4], values=[-2147483648, -2147483648, 0, 2147483647]
Negatives LIS: length=3, indices=[1, 3, 4], values=[-3, -2, 0]
Negatives LNDS: length=4, indices=[1, 2, 3, 4], values=[-3, -2, -2, 0]
Empty LIS: length=0, indices=[], values=[]
Empty LNDS: length=0, indices=[], values=[]
Single LIS: length=1, indices=[0], values=[42]
Single LNDS: length=1, indices=[0], values=[42]
Mixed LIS: length=2, indices=[3, 4], values=[0, 1]
Mixed LNDS: length=4, indices=[0, 1, 3, 4], values=[0, 0, 0, 1]
```

**Output analysis:**

- `Example`: differs solely in that LNDS is allowed to take both 2s. Both sequences are reconstructed in original index order.
- `Duplicates`: LIS has length 1; the `tails` code upon seeing equal 2s may use the **last index** because it overwrites the tail each time. LNDS keeps all four copies, length 4.
- `Decreasing`: no two elements in index order satisfy increasing or non-decreasing, so length is 1. The code selects the last element via tail updates, which is still valid.
- `Increasing`: every element of the input lies in the optimal subsequence for both variants.
- `Extremes`: the code uses direct integer comparison, safely handling both `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.
- `Negatives`: negative numbers can appear in the subsequence and are compared normally.
- `Empty`: both functions return `Result(0, [], [])`; do not access `tailsIndex[-1]` when n=0.
- `Mixed`: LNDS can use three 0s before 1, whereas LIS cannot pick more than one 0.

**Cross-check inside the program:** The `show` method invokes both O(n²) DP and O(n log n) `tails`, verifies the **same optimal length**, and checks the subsequence against the original indices. The two methods may pick different subsequences that are equally optimal; the program only compares lengths, not requiring identical index arrays.

### Why is `parent` assigned before overwriting `tailsIndex[pos]`?

In the code:

```java
if (pos > 0) {
    parent[i] = tailsIndex[pos - 1];
}
tailsIndex[pos] = i;
```

First we must read the endpoint of the length-`pos` sequence **already existing in the prefix**, and only then update the representative of length `pos+1`. Overwriting the wrong slot before computing the predecessor risks self-pointing to i or using a representative not from the past. Having the two lines in the right order guarantees `parent[i] < i` and yields a valid reconstruction chain.

## 11. Important Edge Cases

| Case | Correct handling |
| --- | --- |
| Empty array | LIS=LNDS=0, result is an empty sequence |
| Single element | Length 1 |
| All elements equal | LIS=1, LNDS=n if n>0 |
| Strictly increasing array | LIS=LNDS=n |
| Strictly decreasing array | LIS=LNDS=1 if n>0 |
| Negative numbers and 0 | No special rule; compare directly |
| `Integer.MIN_VALUE`, `Integer.MAX_VALUE` | Do not compare via subtraction that can overflow |
| Multiple optimal LIS/LNDS | Return any valid one if there is no secondary criterion |
| Only length needed | Storing `parent` is not strictly necessary |
| Want number of LISs | Different problem: needs additional counting logic, not directly from `tails` |
| Want maximum sum over an increasing subsequence | Different problem: length and sum are different objectives |
| Want longest contiguous increasing subarray | Different problem: usually a single O(n) pass |

### LIS is not the same as LCS

**LIS** on a numeric array chooses a subsequence by the increasing relation of **values**. **LCS** (*longest common subsequence*) between **two** sequences chooses a subsequence having the **same values in the same order** in both inputs. The two problems have different DP formulations. One can reduce certain cases of LIS to LCS with a suitably sorted and deduplicated sequence, but that should not be treated as the default method or lead to confusing the definitions when duplicate elements exist.

## 12. Extensions and Algorithm Selection

### When n is small

If n is only a few hundred to a few thousand and time allows, O(n²) DP is usually easy to explain, verify, and modify in transition conditions. It is especially useful when the problem adds constraints that make the optimal `tails` strategy **no longer directly applicable**.

### When n is large

If you only care about pure LIS/LNDS by value order, `tails` + binary search has O(n log n) time complexity and O(n) memory, suited for significantly larger n. Make sure you understand `lower_bound`/`upper_bound` and that `parent` stores **element indices in the original input**.

### When counting optimal subsequences

Counting the number of LISs is a different problem: you can use DP storing a **pair (best length, number of ways)** at each position, summing the counts of predecessors that lead to the same best length. You must specify whether to count by **index tuples** or by **distinct value sequences**: if values repeat, the two definitions yield different results.

Some LIS-counting problems can be accelerated with **coordinate compression + Fenwick tree / segment tree**, storing `(bestLength, count)` pairs for values smaller than x. In the strict case, query values **strictly less than x**, while in LNDS query **at most x**; be careful how updates are ordered when equal values occur. Do not deduce a counting formula merely from the size of `tails`.

### When finding a decreasing or non-increasing subsequence

You can reverse the comparison direction:

- **LDS (strictly decreasing):** the next element must be `<` the previous element.
- **LNIS (non-increasing):** the next element must be `<=` the previous element.

One way to adapt on integers is to flip the comparison operator rather than **negating `-x`**, because `-Integer.MIN_VALUE` overflows `int` and does not produce a valid negated value. If you choose to convert by transforming keys, handle the value range carefully.

### Objectives with additional constraints

If the problem adds limits on total cost, index distance, number of selected elements, or asks to maximize sum instead of length, the DP state may need to change. The `tails` technique works when the property "a smaller tail is never worse for any future" holds; if added constraints break that property, you cannot carry the O(n log n) algorithm over verbatim into the new problem.

## 13. Common Mistakes

1. **Using a contiguous subarray instead of a subsequence.** LIS may skip positions, but may not reverse index order.
2. **Confusing `<` and `<=` in DP.** Strict LIS excludes equal values; LNDS allows them.
3. **Using `lower_bound` for LNDS as well.** When equal elements exist, this fails to increase length and accidentally computes LIS.
4. **Using `upper_bound` for LIS.** This allows equal values to chain and can inflate the length wrongly.
5. **Treating `tails` as the subsequence to return.** `tails` stores the best tails of **different subsequences**, not necessarily corresponding to an actual subsequence.
6. **Omitting `parent` and `tailsIndex` when the problem asks to output the sequence.** Storing only `tails` values is generally insufficient to reconstruct exact original indices.
7. **Storing values instead of indices in `parent[i]`.** When values duplicate, positions cannot be distinguished; store indices.
8. **Not handling n=0.** Using `tailsIndex[length−1]` when `length=0` leads to a negative index access.
9. **Taking only `dp[n−1]` as the answer.** An optimal subsequence can end before the last position; take the max over all `dp[i]`.
10. **Updating `dp[i]` when no valid j exists.** `dp[i]` is initialized to 1 for the singleton `[a[i]]`, not 0.
11. **Assuming subsequences of the same length can be reordered arbitrarily.** Correctness depends on original index order; do not sort the input before selecting.
12. **Counting ways using `length` of `tails`.** `length` is only the maximum length, not the number of optimal subsequences.
13. **Forgetting to distinguish indices and values in the output.** With equal values, index outputs can differ even for identical value sequences.
14. **Assuming the code finds the lexicographically smallest sequence.** The basic algorithm returns one optimal subsequence and promises no secondary criterion without explicit tie-breaking.
15. **Comparing by subtracting two ints.** `a[i]-a[j]` can overflow; use comparison operators directly.
16. **Using library `binarySearch` without understanding duplicate rules.** An equality-finding function can return any position among duplicates; LIS/LNDS require exact first `>=` or `>` boundaries.
17. **Assigning `parent` from a non-existent tail.** Only assign `parent[i]=tailsIndex[pos−1]` when `pos>0`.
18. **Overwriting input elements when updating `tails`.** Update the tail index table or values table; do not mutate `a`.
19. **Failing to test an all-equal sequence.** This is the easiest case to catch mixing up LIS and LNDS.
20. **Not proving the smallest-tail strategy.** Keeping smaller tails is safe because it does not lose the ability to append valid future elements, yet this argument does not hold automatically for every constrained variant.
21. **Confusing O(n²) DP cost with O(n log n) `tails`.** Both share the same goal but have different complexities.
22. **Forgetting that reconstruction also requires memory.** Returning original indices needs `parent` or another reconstruction method; length-only is simpler.
23. **Calling a non-decreasing sequence strictly increasing.** The problem's wording/definition dictates the operator; do not guess from a function name.
24. **Picking one optimal result and claiming it is unique.** Multiple subsequences can share the same maximum length.

## 14. Exercises and Solutions

**Exercise 1.** For `a=[3,1,2,2,4,3,5]`, how long are the LIS and LNDS? Give one subsequence of each type.

**Answer:** LIS=4, e.g. `[1,2,3,5]`. LNDS=5, e.g. `[1,2,2,3,5]`. Both equal 2s can only appear together in LNDS.

**Exercise 2.** `a=[2,2,2,2]`. Why is LIS=1 while LNDS=4?

**Answer:** Every pair of consecutive values is equal. The relation `x<y` cannot chain equal values, whereas `x<=y` allows it. LNDS takes all four elements.

**Exercise 3.** Write the `dp[i]` recurrence for LIS.

**Answer:** `dp[i]=1+max(dp[j])` over all `j<i` with `a[j]<a[i]`, or 1 if no suitable j exists. The result is `max dp[i]`, or 0 for an empty array.

**Exercise 4.** In the `tails` solution, when processing an x equal to the last element of `tails`, what happens?

**Answer:** For LIS, `lower_bound` returns the index of the element **`>=x`**, so it replaces at that index, **not extending merely on equality**. For LNDS, `upper_bound` finds the first element **`>x`**; if x equals the last tail, it is appended after it and `length` can increase.

**Exercise 5.** Input `[1,6,2,3,4,0]` yields final `tails` `[0,2,3,4]` (strict). Can we print `tails` as an LIS?

**Answer:** No. The 0 appears after 2, 3, 4 so `[0,2,3,4]` is not a subsequence in original order. `[1,2,3,4]` is a true LIS; `parent` is needed to reconstruct it.

**Exercise 6.** For n=100,000, roughly how many pair checks does the two-loop DP perform before checking the increasing condition?

**Answer:** Roughly `n(n−1)/2 ≈ 4,999,950,000` pairs, which is huge. `tails` + O(n log n) binary search is much more suitable for basic LIS/LNDS.

**Exercise 7.** Why does the `tails` technique store the smallest tail for each length instead of the largest tail?

**Answer:** Between two sequences of the same length, the one with the smaller tail can be followed by **at least** all future values that the larger-tail one can follow. Keeping the smaller tail therefore loses no opportunity to reach maximum length.

**Exercise 8.** For `a=[9,7,5,3]`, what are LIS/LNDS both equal to? In the `fast` code, what value can end up used as the final length-1 subsequence?

**Answer:** Both equal 1. The code always replaces the length-1 tail with a smaller value, so after finishing the scan, the returned subsequence can be `[3]` at index 3, which is still optimal.

**Exercise 9.** Why do the O(n²) and O(n log n) functions not necessarily return the exact same index set?

**Answer:** The problem can have multiple optimal solutions; different predecessor-selection and tail-replacement policies produce different subsequences, as long as the length and value/index conditions are valid.

**Exercise 10.** Given `a=[0,0,1,0,1]`. What are the lengths of LIS and LNDS?

**Answer:** LIS=2, e.g. `[0,1]`. LNDS=4, e.g. `[0,0,0,1]` with indices `[0,1,3,4]`. Equal 0 values are chained in LNDS.

**Exercise 11.** Can two inputs with the same multiset of values but different orders have different LIS lengths?

**Answer:** Yes. `[1,2,3]` has LIS=3, while `[3,2,1]` has LIS=1; LIS depends on **order of appearance**, not only on the multiset of values.

**Exercise 12.** A problem asks for "an increasing subsequence with the maximum **sum**" rather than "the most elements"; can you reuse the exact `dp[i]` length formula?

**Answer:** No. The objective has changed, so you must design a different DP value: e.g., maximum sum ending at i transitioning from valid predecessors, handling negative sums and the requirement of at least one element separately. Maximum length does not mean maximum sum.

## Key Takeaways

**LIS** requires **`<`** increasing, **LNDS** allows **`<=`**; both are **subsequences**, not contiguous subarrays. O(n²) DP uses `dp[i]` = best length ending at i, checks all `j<i`, and reconstructs via `parent`. The fast O(n log n) method maintains the **smallest ending tail for each length** and uses binary search: LIS finds the **first position with tail ≥ x** (*lower bound*), while LNDS finds the **first with tail > x** (*upper bound*). **Do not print `tails` as a subsequence**; recovering real indices/values requires storing `tailsIndex` and `parent`. Repeated equal elements form the most important test suite to distinguish the two variants properly.
