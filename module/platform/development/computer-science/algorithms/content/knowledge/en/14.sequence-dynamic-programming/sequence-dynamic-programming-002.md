# Optimizing Longest Increasing Subsequence with Binary Search

## Learning Objectives

The **Longest Increasing Subsequence** (**LIS**) is a classic problem in **sequence dynamic programming**. The basic dynamic programming version takes `O(n²)` time. By maintaining the **smallest ending value of an increasing subsequence for each length** and using **binary search**, we improve the time complexity to `O(n log(n+1))`.

After this lesson, you will be able to:

1. State the LIS problem precisely, distinguishing **subsequence** from **subarray/substring**, and **strictly increasing** from **non-decreasing**.
2. Formulate the `O(n²)` dynamic programming recurrence, understand its bottleneck, and recognize compressible states for optimization.
3. Implement the `tails + lower_bound` algorithm in `O(n log(n+1))`, and prove its invariant and correctness.
4. **Reconstruct an actual LIS** using a tail index array and predecessor pointers, rather than mistaking the `tails` array for the answer.
5. Handle duplicate elements, negative numbers, empty arrays, `int` extremes, and the difference between `lower_bound`/`upper_bound`.
6. Analyze requirements that **cannot be solved by `tails` alone**, such as counting LISs, finding the lexicographically smallest LIS, weighted LIS, and dynamic data.
7. Run a complete **Java 17+** program with deterministic output and design cross-checking tests.

## 1. Problem Definition

Given an integer array:

\[
a=(a_0,a_1,\ldots,a_{n-1}).
\]

A **subsequence** is formed by selecting some indices:

\[
0\le i_1<i_2<\cdots<i_k<n.
\]

The selected elements **preserve their original order of appearance in the array**, though they do not have to be adjacent.

A **strictly increasing** subsequence satisfies:

\[
a[i_1]<a[i_2]<\cdots<a[i_k].
\]

An **LIS** is a strictly increasing subsequence of maximum length `k`. The basic problem usually asks only for the **maximum length**; another variant asks to **return the subsequence itself or the selected indices**.

Example:

```text
Index:     0   1   2  3  4  5    6   7
Value:    10   9   2  5  3  7  101  18
```

One LIS is:

```text
Values:  [2, 3, 7, 18]
Indices: [2, 4, 5, 7]
Length:  4
```

There is also the LIS `[2,3,7,101]` with indices `[2,4,5,6]`. Thus **an LIS may not be unique**, though the **maximum length** is uniquely determined.

### 1.1. A subsequence is not a subarray

- **Subsequence:** may skip elements in between, without changing order.
- **Subarray:** must be a **contiguous** segment of the array.

In the example above, `[2,3,7,18]` is a subsequence even though indices `2,4,5,7` are not contiguous. You cannot solve LIS using an algorithm that only finds the **longest contiguous increasing segment**.

Counterexample:

```text
a = [1, 9, 2, 8, 3, 7]
```

The subsequence `[1,2,3,7]` has length 4, whereas no contiguous increasing segment has length 4. Confusing the two concepts leads to wrong answers.

### 1.2. Strictly increasing vs. non-decreasing

For the sequence `[1,2,2,3]`:

- **Strictly increasing:** can pick only one of the two 2s, LIS length is **3** (e.g., `[1,2,3]`).
- **Non-decreasing:** can pick both 2s, longest non-decreasing subsequence length is **4**.

The convention in the main lesson is **strictly increasing**, using `<`. A separate section below shows **a single change in the binary search condition** to solve the non-decreasing variant.

### 1.3. Edge cases

| Array | Strict LIS length | A valid subsequence |
| --- | ---: | --- |
| `[]` | 0 | `[]` |
| `[5]` | 1 | `[5]` |
| `[1,2,3,4]` | 4 | `[1,2,3,4]` |
| `[4,3,2,1]` | 1 | Any single element |
| `[2,2,2]` | 1 | `[2]` |
| `[-3,-1,-2,0]` | 3 | `[-3,-2,0]` or `[-3,-1,0]` |

If returning the subsequence is required and multiple answers share the maximum length, the specification must state whether **any LIS** can be chosen or a rule like lexicographically smallest, earliest indices, etc., applies.

## 2. Basic O(n²) Dynamic Programming Solution

The most natural idea is to consider the **LIS ending at each position**.

Let:

\[
dp[i]=\text{length of the strictly increasing LIS ending exactly at }i.
\]

Any increasing subsequence ending at i must have its penultimate element at some index `j<i` with `a[j]<a[i]`, or contain only `a[i]` itself.

Therefore:

\[
dp[i]=1+\max_{\substack{0\le j<i\\a[j]<a[i]}}dp[j],
\]

with the convention that the max over an empty set is 0. The answer is:

\[
L=\max_{0\le i<n}dp[i],
\]

and `L=0` when `n=0`.

### 2.1. Pseudocode

```text
LIS_QUADRATIC(a):
    n <- length(a)
    if n == 0: return 0

    for i from 0 to n-1:
        dp[i] <- 1

        for j from 0 to i-1:
            if a[j] < a[i]:
                dp[i] <- max(dp[i], dp[j] + 1)

    return max(dp[0..n-1])
```

A small example:

```text
a      = [3, 1, 2, 5, 4]
dp     = [1, 1, 2, 3, 3]
answer = 3
```

Explanation:

- For `a[0]=3`, only `[3]` exists, so `dp[0]=1`.
- For `a[1]=1`, no earlier value is smaller than 1, so `dp[1]=1`.
- For `a[2]=2`, append 2 after 1 to get `[1,2]`, so `dp[2]=2`.
- For `a[3]=5`, can append after `[1,2]` to get `[1,2,5]`, so `dp[3]=3`.
- For `a[4]=4`, can append after `[1,2]` to get `[1,2,4]`, so `dp[4]=3`.

**Complexity:** each i checks at most i previous positions, so the total number of pairs is:

\[
\sum_{i=0}^{n-1}i=\frac{n(n-1)}2=\Theta(n^2).
\]

Hence time is `O(n²)` and memory is `O(n)` for the `dp` array.

This approach is easy to prove and very useful as a **testing oracle**. For small n, it can even be simpler than the optimized version. However, when n is large (such as hundreds of thousands of elements), checking all index pairs is usually too expensive.

## 3. From O(n²) to O(n log n): Recognizing Compressible States

In the DP version, many increasing subsequences have the **same length** but **different ending values**. To append a new element `x`, we do not need to keep every choice—only the choice with the **smallest tail**.

Suppose we already have two increasing subsequences of length 3:

```text
S1 = [1, 4, 9]
S2 = [1, 3, 6]
```

For an incoming element `x=7`:

- `S1` cannot append 7 because `9<7` is false.
- `S2` can append 7 to become `[1,3,6,7]` because `6<7` is true.

**For the same length, a smaller ending value is never less advantageous when trying to append future values.**

This is the **state dominance** principle: when finding the **length** of the LIS, we can discard candidates with larger tails while keeping one smallest tail per length.

### 3.1. Defining the `tails` array

After processing a prefix of array `a`, define:

\[
tails[\ell-1]
=\min\{\text{last value of an increasing subsequence of length }\ell\},
\]

for those lengths `\ell` **already achieved**.

In other words:

- `tails[0]`: the **smallest** ending value of an increasing subsequence of length 1.
- `tails[1]`: the **smallest** ending value of an increasing subsequence of length 2.
- ...
- `tails[L-1]`: the smallest ending value of an increasing subsequence of length L, where L is the current LIS length.

**Key invariant:** across the active portion `tails[0..L)`, the values are **strictly increasing**:

\[
tails[0]<tails[1]<\cdots<tails[L-1].
\]

Reason: to have an increasing subsequence of length `\ell+1`, dropping its last element yields an increasing subsequence of length `\ell` with a smaller tail than the original tail. The minimum tail for length `\ell` is therefore strictly smaller than the minimum tail of an increasing subsequence of length `\ell+1`.

Because the active part of `tails` is **sorted**, we can use **binary search** on `tails`, **even though the input array `a` may be completely unsorted**.

That is the core optimization: **do not binary search directly on the original array**, but rather find the boundary on the **ordered DP state**.

## 4. Rule for Updating `tails` with `lower_bound`

For each new element `x=a[i]`, find the index:

\[
p=\operatorname{lowerBound}(tails[0..L),x),
\]

which is the **first index p such that `tails[p]\ge x`**. If none exists, `p=L`.

Then:

1. Set `tails[p]=x`.
2. If `p=L`, increment `L` by 1 because we have just created an increasing subsequence of new length `L+1`.
3. If `p<L`, we only replace an old tail with `x` which is smaller than or equal to it, keeping the number of achieved lengths unchanged.

Why is this right?

- If `p>0`, by definition of lower bound, `tails[p-1]<x`, so there exists an increasing subsequence of length p ending below x. Appending x forms an increasing subsequence of length `p+1`.
- If `p=0`, `[x]` itself is an increasing subsequence of length 1.
- If `p<L`, the previous tail at position p was `>=x`, so replacing it with x does not weaken the optimal state.
- If `p=L`, x is greater than all currently stored minimum tails, so we have just formed an increasing subsequence 1 element longer.

### 4.1. Pseudocode

```text
LIS_LENGTH(a):
    tails <- array of capacity n
    length <- 0

    for each x in a:
        lo <- 0
        hi <- length

        while lo < hi:
            mid <- lo + (hi-lo)/2

            if tails[mid] < x:
                lo <- mid+1
            else:
                hi <- mid

        p <- lo                     // lower_bound: first position >= x
        tails[p] <- x

        if p == length:
            length <- length+1

    return length
```

Notes:

- The searched range is `[0,length)`, not the full allocated capacity of `tails`.
- If `p=length`, this slot is a new position **within the preallocated capacity `n`**, since we process at most n elements.
- `lo + (hi-lo)/2` avoids direct `lo+hi` addition in the binary search template.
- **The condition `tails[mid]<x` is strict inequality.** Thus an x equal to an existing tail **replaces that tail** rather than creating a new length.

### 4.2. Why shouldn't we sort the original array?

If we call `Arrays.sort(a)` and take the whole sorted array as an "increasing subsequence", we can **alter the order of appearance** of the elements, violating the subsequence definition.

Example:

```text
a = [3, 2, 1]
Sorted array: [1, 2, 3]
LIS of a: length 1, not 3
```

LIS depends on both **values** and **index order**. The `tails` algorithm scans elements in their original order, using binary search only on the auxiliary structure to pick the appropriate DP state.

## 5. Step-by-Step Trace on a Standard Example

Input:

```text
a = [10, 9, 2, 5, 3, 7, 101, 18]
```

Update table:

| Index i | Value x | Position p = lower_bound | tails after processing | Current L |
| ---: | ---: | ---: | --- | ---: |
| 0 | 10 | 0 | `[10]` | 1 |
| 1 | 9 | 0 | `[9]` | 1 |
| 2 | 2 | 0 | `[2]` | 1 |
| 3 | 5 | 1 | `[2,5]` | 2 |
| 4 | 3 | 1 | `[2,3]` | 2 |
| 5 | 7 | 2 | `[2,3,7]` | 3 |
| 6 | 101 | 3 | `[2,3,7,101]` | 4 |
| 7 | 18 | 3 | `[2,3,7,18]` | 4 |

Result: **LIS has length 4**.

Interpretation of key steps:

- `10→9→2`: three improvements to the **best tail of length 1**.
- Processing `5`: since `5>2`, an increasing subsequence of length 2 is formed, `tails=[2,5]`.
- Processing `3`: replaces tail 5 with 3, making the length-2 state **easier to extend**.
- Processing `7`: appends after tail 3, reaching length 3.
- Processing `101`: creates length 4.
- Processing `18`: still length 4, but tail 18 is better than 101 if more data follows.

There are at least two LISs of length 4:

```text
[2, 3, 7, 101]
[2, 3, 7, 18]
```

The `tails` algorithm determines the **length**, but the version storing only tail values does not directly give all indices of a complete subsequence. The next section adds pointers to recover a valid answer.

## 6. An Important Pitfall: `tails` Is Not Necessarily an LIS

A very common mistake is running `tails` updates and then **returning the `tails` array itself as an LIS of the input**.

In many examples, it happens to be a valid subsequence; however, that is **not guaranteed**.

Counterexample:

```text
Input = [2, 5, 3, 4, 1]

After 2: tails = [2]
After 5: tails = [2, 5]
After 3: tails = [2, 3]
After 4: tails = [2, 3, 4]
After 1: tails = [1, 3, 4]
```

At the end, `tails=[1,3,4]` **is not a subsequence** of the input, because 1 appears **after** 3 and 4. A real LIS is `[2,3,4]`, of length 3.

Reason: each `tails[t]` describes the **best state for length t+1**, updated at different times. After replacements, tails at different lengths do not necessarily lie on **the same ancestor pointer chain**.

**Rule:** to return the **length**, storing `tails` is enough; to return a **subsequence/index path**, you must also keep the **origin of each state** as each element is processed.

## 7. Reconstructing an LIS with Indices and Predecessors

We maintain two additional arrays:

1. `tailIndex[t]`: the index **in the original array** of the element currently representing the best tail of an increasing subsequence of length `t+1`.
2. `previous[i]`: the index of the element chosen **immediately before `a[i]`** in an increasing subsequence ending at i; if i starts a subsequence, use `-1`.

When processing `a[i]=x` after finding position `p`:

```text
if p > 0:
    previous[i] = tailIndex[p-1]
else:
    previous[i] = -1

tails[p] = x
tailIndex[p] = i

if p == length:
    length++
```

**Operation order is crucial:** you must read `previous[i]` from `tailIndex[p-1]` **before overwriting the tail index at p**. Because `tailIndex[p-1]` comes from an element processed at an index smaller than i with a value smaller than x, the new link is always valid for an increasing subsequence.

Finally:

1. Start from `tailIndex[length-1]` — the index of a best tail for the longest LIS.
2. Follow `previous[index]` backwards to collect the index chain.
3. Reverse or write backwards into the result array.

### 7.1. Predecessor trace on the example

With `[10,9,2,5,3,7,101,18]`:

| i | a[i] | p | previous[i] | Meaning |
| ---: | ---: | ---: | ---: | --- |
| 0 | 10 | 0 | -1 | Sequence of length 1 |
| 1 | 9 | 0 | -1 | Replace length-1 tail |
| 2 | 2 | 0 | -1 | Replace length-1 tail |
| 3 | 5 | 1 | 2 | Append after 2 at i=2 |
| 4 | 3 | 1 | 2 | Append after 2 at i=2 |
| 5 | 7 | 2 | 4 | Append after 3 at i=4 |
| 6 | 101 | 3 | 5 | Append after 7 at i=5 |
| 7 | 18 | 3 | 5 | Append after 7 at i=5 |

When done, the representative tail for length 4 is index 7 (value 18). Pointer chain:

```text
7 -> 5 -> 4 -> 2 -> -1
```

Reversed:

```text
Indices: [2,4,5,7]
Values:  [2,3,7,18]
```

That is **an actual LIS**, because:

- Indices are strictly increasing: `2<4<5<7`.
- Values are strictly increasing: `2<3<7<18`.
- Length 4 equals the optimal length.

### 7.2. Why aren't pointers broken when `tails` changes?

`tailIndex` holds the **current representatives**, whereas `previous[i]` is written **once at the moment i is processed**. That index always points to **an element with index smaller than i**.

Later, `tailIndex[t]` may be replaced to adopt a better tail, but we **do not modify** previously saved `previous` links. The chain chosen at time i remains a valid chain in the prefix before i. Hence walking backwards from the final tail reconstructs a consistent LIS.

**Extra complexity:** `O(n)` memory for `tailIndex` and `previous`; reconstruction takes at most L steps, `O(L)`. Total time remains `O(n log(n+1))`.

## 8. Exact Binary Search on `tails`

For **strictly increasing** LIS, we need:

\[
\operatorname{lowerBound}(tails,x)
 =\text{the first index with }tails[p]\ge x.
\]

Pseudocode:

```text
LOWER_BOUND(tails, length, x):
    lo = 0
    hi = length

    while lo < hi:
        mid = lo + (hi-lo)/2

        if tails[mid] < x:
            lo = mid+1
        else:
            hi = mid

    return lo
```

The two monotonic regions are:

```text
tails[t] < x             | tails[t] >= x
       false at index...? 
In fact: the "< x" condition holds on a prefix,
the ">= x" condition holds on a suffix.
```

You can visualize it directly on `tails=[2,3,7,18]` and `x=5`:

```text
tails:   [2, 3, 7, 18]
          <  <  >= >=
                ^
            lower_bound = 2
```

Replacing `tails[2]` with 5 gives `[2,3,5,18]`, still strictly increasing.

**Note on Java API:** `Arrays.binarySearch` returns **any matching key index** when duplicates exist and is not directly a `lower_bound`/`upper_bound` API with the exact contract above. Within active strict `tails` there are no duplicate values, yet writing an explicit `lowerBound` still guarantees the condition and facilitates reuse for variants.

### 8.1. Keep the search range exact

Only search within `tails[0..length)` — the **established** tail values. If you allocate an `int[n]` array whose unused slots default to 0, searching over **all n elements** can treat spurious 0s as data and cause wrong results.

With arrays containing negative numbers, this bug is especially obvious: unused slots filled with 0 do not mean DP states with tail 0 exist.

### 8.2. Safe mid index and comparisons

- Use `mid = lo + (hi-lo)/2` to avoid directly adding `lo+hi`.
- Use the comparison `tails[mid] < x`, **not `tails[mid] - x` to decide**, because subtracting two `int` values near extremes can overflow.
- `hi=length` is an **exclusive** right bound; do not read `tails[length]` inside the search loop.
- For an empty array, `length=0`, the search loop does not run and returns 0.

## 9. Correctness Proof of the O(n log n) Algorithm

We need to prove the **invariant**, **extendability**, **optimal length**, and **termination**.

### 9.1. Main invariant

After processing `a[0..i)`:

1. `length=L` equals the maximum length **achieved in that prefix**.
2. For each `0≤t<L`, there exists an increasing subsequence of length `t+1` in the prefix ending at `tails[t]`.
3. Among all increasing subsequences of length `t+1` in the prefix, `tails[t]` is the **smallest ending value**.
4. The sequence of tails `tails[0..L)` is strictly increasing.

For the reconstruction version, there is an additional invariant: `tailIndex[t]` is a valid ending index with value `tails[t]`, and `previous` links to elements at smaller indices with smaller values.

### 9.2. Initialization

Before processing any elements, `L=0`. There are no non-empty subsequences, so the set of stored states is empty and the invariant holds trivially.

### 9.3. Maintenance when adding x

Assume the invariant holds before element `x=a[i]`. Let `p` be the first index in `tails` with tail `>=x`; if none exists, `p=L`.

- If `p=0`, choose the subsequence consisting only of x, length 1.
- If `p>0`, we know `tails[p-1]<x`. By the invariant, there is an increasing subsequence of length p ending at value `tails[p-1]` at a position **that appeared before i**. Appending x yields an increasing subsequence of length `p+1` ending at x.
- If `p<L`, the old tail for length `p+1` had value `>=x`. Replacing it with x makes the minimum tail of this length as good or better than before. Other lengths need no changes.
- If `p=L`, x is greater than the minimum tail of length L. Thus a sequence of length `L+1` is created and `length` is incremented by 1.

Because `p` is the first boundary position, for `p>0` we have `tails[p-1]<x`; for `p<L-1`, the old next value `tails[p+1]>tails[p]\ge x`. Hence after updating, `tails` remains **strictly increasing** over its active range.

All remaining states still describe valid subsequences of the new prefix. No subsequence ending at x can be longer than `p+1`, as that would require a tail of a prefix subsequence longer than p to be smaller than x, contradicting the definition of p as the lower bound on the minimum tails.

### 9.4. Termination and optimality

After processing all n elements, the invariant gives:

- There exists an increasing subsequence of length L.
- No increasing subsequence of length exceeding L exists, otherwise the algorithm would have created a state for that length at the time the last element of that subsequence was processed.

Therefore, `L` is the exact LIS length of the entire input.

### 9.5. Termination

- The outer loop traverses exactly n elements.
- In each binary search, the interval length `hi-lo` strictly decreases while `lo<hi`.
- The reconstruction loop follows at most L pointers backwards; each pointer points to a **smaller** index, so there are no cycles.

The algorithm terminates for every valid finite array.

## 10. Complexity and Trade-offs

Let L be the LIS length, `0≤L≤n`.

| Algorithm | Time | Auxiliary memory | Can reconstruct an LIS? |
| --- | --- | --- | --- |
| Position-ending DP | `O(n²)` | `O(n)` | Yes, if keeping `parent[i]` |
| `tails` + binary search, length only | `O(n log(n+1))` | `O(n)` when allocating `int[n]`; only L slots active | Not yet, if storing values only |
| `tails` + `tailIndex` + `previous` | `O(n log(n+1))` | `O(n)` | Yes, plus `O(L)` to trace back |
| Length tracking and dynamic value set | `O(n log(n+1))` | `O(L)` tail states, if using a dynamic array | No, if not keeping pointers |

For each element:

- Searching the boundary in at most L elements of `tails` takes `O(log(L+1))`.
- Writing the tail and pointer takes `O(1)`.
- Across n elements, the total takes `O(n log(n+1))`.

If there is only one element or an empty array, the algorithm handles it directly without needing "log of 0"; the `O(n log(n+1))` notation conveniently expresses the bound for all n.

**Conclusion:** the optimization comes from **compressing multiple DP states of the same length into the smallest tail** and **finding the replacement slot with binary search**, not from merely "turning on a binary search function" inside the `O(n²)` DP.

## 11. Java 17+: Runnable Program and Reconstructing an LIS

Save the code as **`LISBinarySearchDemo.java`**. The program demonstrates:

- `O(n²)` DP for comparison.
- `O(n log(n+1))` strict LIS with **recovered indices and subsequence**.
- **Non-decreasing** variant using upper bound.
- Duplicate-element and empty-array cases.
- Keeping the input array unmodified.

```java
import java.util.Arrays;
import java.util.Objects;

public class LISBinarySearchDemo {

    public record Result(
            int length,
            int[] indices,
            int[] sequence) {
    }

    // First index in a[0..size) whose value is >= x.
    static int lowerBound(int[] a, int size, int x) {
        int lo = 0;
        int hi = size;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;

            if (a[mid] < x) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }

        return lo;
    }

    // First index in a[0..size) whose value is > x.
    static int upperBound(int[] a, int size, int x) {
        int lo = 0;
        int hi = size;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;

            if (a[mid] <= x) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }

        return lo;
    }

    // Strictly increasing LIS with reconstruction.
    // Input is never modified.
    public static Result lisStrict(int[] input) {
        Objects.requireNonNull(input, "input");

        int n = input.length;
        int[] tails = new int[n];
        int[] tailIndex = new int[n];
        int[] previous = new int[n];
        Arrays.fill(previous, -1);

        int length = 0;

        for (int i = 0; i < n; i++) {
            int x = input[i];
            int pos = lowerBound(tails, length, x);

            if (pos > 0) {
                previous[i] = tailIndex[pos - 1];
            }

            tails[pos] = x;
            tailIndex[pos] = i;

            if (pos == length) {
                length++;
            }
        }

        int[] indices = new int[length];
        int current = length == 0 ? -1 : tailIndex[length - 1];

        for (int k = length - 1; k >= 0; k--) {
            indices[k] = current;
            current = previous[current];
        }

        int[] sequence = new int[length];
        for (int k = 0; k < length; k++) {
            sequence[k] = input[indices[k]];
        }

        return new Result(length, indices, sequence);
    }

    // Longest NON-DECREASING subsequence: equality may extend.
    public static int nonDecreasingLength(int[] input) {
        Objects.requireNonNull(input, "input");

        int[] tails = new int[input.length];
        int length = 0;

        for (int x : input) {
            int pos = upperBound(tails, length, x);
            tails[pos] = x;

            if (pos == length) {
                length++;
            }
        }

        return length;
    }

    // O(n^2) DP, useful as an independent test oracle.
    public static int quadraticLength(int[] input) {
        Objects.requireNonNull(input, "input");

        int n = input.length;
        int[] dp = new int[n];
        int answer = 0;

        for (int i = 0; i < n; i++) {
            dp[i] = 1;

            for (int j = 0; j < i; j++) {
                if (input[j] < input[i]) {
                    dp[i] = Math.max(dp[i], dp[j] + 1);
                }
            }

            answer = Math.max(answer, dp[i]);
        }

        return answer;
    }

    public static void main(String[] args) {
        int[] data = {10, 9, 2, 5, 3, 7, 101, 18};
        Result result = lisStrict(data);

        System.out.println("Input: " + Arrays.toString(data));
        System.out.println("LIS length: " + result.length());
        System.out.println("LIS indices: "
                + Arrays.toString(result.indices()));
        System.out.println("One LIS: "
                + Arrays.toString(result.sequence()));
        System.out.println("Quadratic DP length: "
                + quadraticLength(data));

        int[] duplicates = {1, 2, 2, 3};
        System.out.println("Strict [1, 2, 2, 3]: "
                + lisStrict(duplicates).length());
        System.out.println("Non-decreasing [1, 2, 2, 3]: "
                + nonDecreasingLength(duplicates));

        int[] allEqual = {2, 2, 2};
        System.out.println("Strict [2, 2, 2]: "
                + lisStrict(allEqual).length());
        System.out.println("Non-decreasing [2, 2, 2]: "
                + nonDecreasingLength(allEqual));

        System.out.println("Empty LIS length: "
                + lisStrict(new int[0]).length());
        System.out.println("Input unchanged: "
                + Arrays.toString(data));
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac LISBinarySearchDemo.java
java LISBinarySearchDemo
```

**Exact standard output:**

```text
Input: [10, 9, 2, 5, 3, 7, 101, 18]
LIS length: 4
LIS indices: [2, 4, 5, 7]
One LIS: [2, 3, 7, 18]
Quadratic DP length: 4
Strict [1, 2, 2, 3]: 3
Non-decreasing [1, 2, 2, 3]: 4
Strict [2, 2, 2]: 1
Non-decreasing [2, 2, 2]: 3
Empty LIS length: 0
Input unchanged: [10, 9, 2, 5, 3, 7, 101, 18]
```

### 11.1. Explaining easily confused details in the code

- `lowerBound` finds the first position with value `>=x`, used to compute **strictly increasing LIS**.
- `upperBound` finds the first position with value `>x`, used for **non-decreasing subsequence** when equal elements may extend.
- The `tails` array has capacity n, but only `[0,length)` is valid DP state; do not search unused slots.
- `tailIndex[pos]` stores the **index of the tail element in the input array**, not the value x.
- `previous[i]` stores the parent at the time the state was built and is not altered later when other tail states are replaced.
- The reconstruction loop writes backwards from the best tail into `indices`, so the returned result is sorted **in increasing index order**.
- `Result` is a Java record, available since JDK 16 and standard in **Java 17+**. It bundles length, index array, and value array.
- `lisStrict` does not modify the `input` array: assignments only affect auxiliary arrays.
- `quadraticLength` computes independently using the classical DP formula, useful for randomized cross-checking on many short inputs.
- For `new int[0]`, the tail and pointer arrays are empty, the loop does not execute, and the result is `0` with two empty result arrays.
- Comparisons use `<`, `<=` instead of subtracting two `int` values, avoiding subtraction overflow with `Integer.MIN_VALUE`/`Integer.MAX_VALUE`.
- A sequence can have multiple LISs: this code returns **one** subsequence depending on the tail-update policy. Since the problem imposes no preference among LISs, this is a valid result.

### 11.2. What changes if returning a non-decreasing LIS?

To reconstruct **a non-decreasing subsequence** rather than just its length, you can apply the same `tailIndex`/`previous` structure, changing the position lookup to:

```java
int pos = upperBound(tails, length, x);
```

When `pos>0`, we have `tails[pos-1] <= x` (equality allowed); the pointer chain must therefore satisfy **non-decreasing values**. Do not apply a strictly increasing value check to the result of the non-decreasing variant.

In the main program, `nonDecreasingLength` **only returns the length** to highlight the single binary search condition change; it does not promise to return indices or a reconstructed sequence.

## 12. Why Does `lower_bound` Differ from `upper_bound` on Duplicate Elements?

This is one of the most critical parts of optimizing LIS.

| Problem | Extension condition | Boundary searched in `tails` | Check in binary search |
| --- | --- | --- | --- |
| **Strictly increasing** LIS | `previous < x` | **lower_bound**: first `>=x` | `if tails[mid] < x then lo=mid+1` |
| **Non-decreasing** subsequence | `previous <= x` | **upper_bound**: first `>x` | `if tails[mid] <= x then lo=mid+1` |

Example:

```text
Input: [2, 2, 2]
```

**Strict LIS, lower bound:**

```text
x=2 -> tails [2]
x=2 -> replace tails[0], still [2]
x=2 -> replace tails[0], still [2]
Length = 1
```

**Non-decreasing, upper bound:**

```text
x=2 -> tails [2]
x=2 -> insert after all tails <=2: [2,2]
x=2 -> insert after all tails <=2: [2,2,2]
Length = 3
```

For the non-decreasing variant, `tails` only needs to be **non-decreasing**, no longer strictly increasing; hence choosing upper bound allows length to multiply across equal elements.

**Common mistake:** changing the word "increasing" to "non-decreasing" in the specification while forgetting to change the comparison operator. When duplicate elements exist, the length can differ as drastically as 1 versus n.

## 13. Tracing Another Example with Negative Numbers

Consider:

```text
a = [3, 4, -1, 0, 6, 2, 3]
```

Tail table:

| Value x | `tails` after update | L |
| ---: | --- | ---: |
| 3 | `[3]` | 1 |
| 4 | `[3,4]` | 2 |
| -1 | `[-1,4]` | 2 |
| 0 | `[-1,0]` | 2 |
| 6 | `[-1,0,6]` | 3 |
| 2 | `[-1,0,2]` | 3 |
| 3 | `[-1,0,2,3]` | 4 |

So the LIS length is **4**, for instance `[-1,0,2,3]` at indices `2,3,5,6`.

This illustrates:

1. Not all initial elements need to be positive.
2. Binary search operates on `tails` **kept sorted by invariant**, without sorting the input.
3. A new negative value can greatly improve the tails of short subsequences, creating opportunities to append future elements.
4. A smallest number appearing late does not automatically produce a long LIS — index order must still be respected.

## 14. Other LIS Requirements Not Solved by `tails` Length Alone

### 14.1. Counting the number of LISs

With:

```text
a = [1, 3, 5, 4, 7]
```

There are two LISs of length 4:

```text
[1, 3, 5, 7]
[1, 3, 4, 7]
```

The `tails` algorithm gives **length 4**, but does not tell us there are **two** ways to choose it. Because each length keeps only one smallest tail, information about **the number of ways to reach a state** can be discarded.

To count the number of LISs by **index tuples** (equal-valued elements at different positions still count as distinct choices), we can use DP:

- `len[i]`: length of LIS ending at i.
- `count[i]`: number of increasing subsequences of length `len[i]` ending at i.
- Initialize `len[i]=1` and `count[i]=1`.
- For each `j<i` with `a[j]<a[i]`:
  - If `len[j]+1>len[i]`, update `len[i]=len[j]+1`, `count[i]=count[j]`.
  - If `len[j]+1==len[i]`, add `count[j]` to `count[i]`.
- Let `L=max_i len[i]`; the answer for the number of ways is `sum_{i:len[i]=L}count[i]`.

This method takes `O(n²)` time. If n is large, you can use a **Fenwick tree or segment tree over compressed values**, storing `(best length, count)` pairs with a careful combine rule, rather than using `tails` alone.

**Note:** the number of ways can be huge, exceeding `long`; the problem may require computing modulo, or using `BigInteger` if exact integers are needed. When n=0, the convention for counting the empty LIS may be 0 or 1 depending on the specification — this must be stated explicitly.

### 14.2. Weighted LIS

If each element also has a benefit weight `w[i]` and the objective is the **maximum total weight** of an increasing subsequence, the problem is no longer merely optimizing **length**.

A state such as:

\[
best[i]=w[i]+\max_{\substack{j<i\\a[j]<a[i]}}best[j]
\]

must consider both the key value and accumulated benefit. If an empty sequence is allowed or weights can be negative, base values must be defined accurately. `tails`, storing only the smallest tail per length, **does not hold enough total-weight information** to solve this variant.

You can use `O(n²)` DP, or when suitable, compress values and use a Fenwick/segment tree to query the maximum over smaller keys.

### 14.3. Lexicographically smallest LIS or index-preference requirements

The reconstruction version in Section 7 returns **an** LIS, without proving it is the lexicographically smallest LIS, nor necessarily favoring earliest indices in all tie situations.

If the specification requires:

- The **lexicographically smallest** LIS values;
- The **lexicographically smallest** index sequence;
- An LIS stably ordered by a secondary criterion;
- Listing **all** LISs;

then you must add state, tie-breaking rules, reconstruction logic, or a specialized algorithm. Do not add an ad-hoc comparison when updating `tails` and assume it guarantees a secondary optimality rule.

### 14.4. Multi-attribute LIS

For example, each record is a rectangle `(width,height)` and must be **strictly increasing in both dimensions**. A common technique:

1. Sort by `width` ascending.
2. When `width` ties, sort `height` **descending**.
3. Run **strict** LIS on the sorted `height` sequence.

Descending `height` order within equal-`width` groups prevents picking two records with the same `width` in a strictly increasing `height` sequence. This is a transformation with specific preconditions and tie-handling, **not** a blanket rule that "just sorting by width then taking LIS on height" always works.

### 14.5. Dynamic data updates/deletions

When only **appending elements to the end** of a stream, you can update `tails` for each new element in `O(log(L+1))` and maintain the **LIS length of the prefix**.

However, if you allow **deleting**, **changing values**, or **inserting in the middle** of already-processed elements, tail states and order relations can change broadly. You cannot take the append-only single-element update and claim it handles arbitrary dynamic queries in the same time.

## 15. Connection to Patience Sorting

The `tails` algorithm is also often explained via **patience sorting**:

- Read each card in order.
- Find the **first** pile whose top card is **greater than or equal to** the new card's value (in the strict LIS variant under this convention).
- Place the card onto that pile; if no such pile exists, start a new pile.
- The number of piles at the end equals the strict LIS length.

The top value of each pile corresponds to `tails[t]`. Pile tops form an increasing sequence, so the target pile can be found using binary search.

**Do not confuse:** the number of piles equals the **length** of the LIS, but merely reading the pile tops from left to right **does not always yield a valid subsequence**, just like the counterexample `[2,5,3,4,1]`. To reconstruct an LIS, you still need links between cards/indices when placing them onto piles.

The patience sorting viewpoint helps explain why the algorithm maintains an array of "best tails" and why each element needs only one boundary search.

## 16. Testing the Algorithm and Invariants

For real code, test **not only the length** but also the **validity of the reconstructed sequence**.

### 16.1. Mandatory test cases

| Input | Strict LIS | Non-decreasing | Note |
| --- | ---: | ---: | --- |
| `[]` | 0 | 0 | Do not access index 0 |
| `[5]` | 1 | 1 | Single-element array |
| `[1,2,3,4]` | 4 | 4 | Already increasing |
| `[4,3,2,1]` | 1 | 1 | Fully decreasing |
| `[2,2,2]` | 1 | 3 | Distinguishes `<`/`<=` |
| `[1,2,2,3]` | 3 | 4 | Duplicate elements |
| `[3,1,2,5,4]` | 3 | 3 | Multiple LISs exist |
| `[-3,-1,-2,0]` | 3 | 3 | Negative values |
| `[10,9,2,5,3,7,101,18]` | 4 | 4 | Reconstruction illustration |
| `[3,4,-1,0,6,2,3]` | 4 | 4 | Multiple tail improvements |

You should also add cases with `Integer.MIN_VALUE` and `Integer.MAX_VALUE` to catch subtraction overflow in comparisons, and cases with many duplicate elements to check against exceeding element count.

### 16.2. Result property checks

Suppose the function returns `Result(length,indices,sequence)`. A correct result must satisfy:

1. `0≤length≤n`.
2. `indices.length==length` and `sequence.length==length`.
3. For every k: `0≤indices[k]<n`, `sequence[k]==a[indices[k]]`.
4. Indices are strictly increasing: `indices[k-1]<indices[k]`.
5. Values are strictly increasing: `sequence[k-1]<sequence[k]`.
6. `length==quadraticLength(a)` when using the quadratic DP as an oracle on small data.
7. The input is unchanged if the function's contract requires it.

Do not check only that `sequence` is sorted ascending: an ascending sequence that **does not appear in the input's index order** is not necessarily a valid subsequence.

### 16.3. Randomized cross-check testing

Across many short arrays (e.g. lengths 0 to 30, with values drawn from a narrow range so duplicates occur often):

1. Compute `quadraticLength`.
2. Compute `lisStrict`.
3. Compare lengths.
4. Verify all indices and values in the reconstructed sequence.
5. Verify the input is unchanged.

This is testing with an independent oracle, far better than just passing a single example. For very short arrays, you can enumerate every subset of indices for a brute-force LIS as a second oracle, though its `2^n` cost is unsuitable for large n.

### 16.4. Runtime invariant checks

In a debug build, after each element x, you can assert:

- `0≤length≤i+1`.
- `tails[0..length)` is strictly increasing for strict LIS.
- If `length>0`, each `tailIndex[t]` is an index `≤i`.
- `input[tailIndex[t]]==tails[t]`.
- When pointers are stored, `previous[i]` is either -1 or less than i; if not -1, then `input[previous[i]]<input[i]`.

These assertions do not replace the global proof of "minimum tail per length", but they are very effective at catching off-by-one and reconstruction bugs early.

## 17. Common Mistakes

1. **Confusing subsequence with subarray**: computing only the longest contiguous increasing segment and returning it as LIS.
2. **Sorting the input before computing LIS**: destroys original index order.
3. **Binary searching on the unsorted input**, rather than on the maintained increasing `tails` range.
4. **Using `upper_bound` for strict LIS**: equal elements get chained and inflate length wrongly.
5. **Using `lower_bound` for non-decreasing subsequence**: prevents chaining equal elements.
6. **Searching the entire allocated `tails` array**, including unused 0 values, rather than `[0,length)`.
7. **Always appending to `tails`** instead of **replacing the first tail ≥x**: can produce a non-increasing array or overcount length.
8. **Returning `tails` as an actual LIS**: after tail replacements, `tails` may not be a subsequence of the input.
9. **Updating `tailIndex` before recording `previous`**, losing a needed parent index depending on convention.
10. **Forgetting to set `previous[i]=-1`** when an element starts a sequence.
11. **Choosing a parent index not smaller than i**: can create out-of-order links or cycles.
12. **Using subtraction to compare two extreme integers**, causing `int` overflow.
13. **Not handling an empty array** and reading `tailIndex[length-1]` when `length=0`.
14. **Assuming there is a unique LIS**; on many inputs, multiple subsequences share the optimal length.
15. **Assuming `tails` counts the number of ways to form an LIS**; it has already merged/discarded many candidates of the same length.
16. **Misstating complexity**: the algorithm has one loop of n and an `O(log n)` binary search inside, not `O(n²)` due to nested loops in other functions.
17. **Not preserving the input per contract** when using another selection/sorting step to "assist" LIS.
18. **Forgetting the strict/non-decreasing distinction in reconstruction checks**, causing test assertions to mismatch the algorithm.

## 18. Practical Workflow for Solving LIS Problems

When reading a problem involving increasing subsequences, follow these steps:

1. **Confirm the subsequence type:** must it be contiguous? If contiguous is required, it is not standard LIS.
2. **Confirm the relation:** strictly increasing (`<`) or non-decreasing (`<=`)?
3. **Confirm the output:** length, one subsequence, count of ways, lexicographically smallest, or total weight?
4. **Confirm the n constraint:** if n is small, `O(n²)` DP is easy to understand; if n is large and only length/one solution is needed, use `tails` + binary search.
5. **Choose the invariant:** smallest tail for each length; keep the active `tails` region sorted.
6. **If reconstruction is needed:** add `tailIndex` and `previous` during construction; do not backtrack directly from the final `tails` array.
7. **Test:** empty, increasing, decreasing, duplicates, negatives, extremes; cross-check with quadratic DP on short arrays.
8. **Optimize further only for different requirements:** counting, dynamic data, weighted LIS, and multi-dimensional constraints may need additional structures/algorithms.

## 19. Self-Check Exercises

**Exercise 1 — Recognizing the definition.** Given `a=[1,9,2,8,3,7]`. Give a strictly increasing subsequence of length 4. Why can't you take a contiguous segment of length 4 from this array?

**Exercise 2 — Basic DP.** For `a=[3,1,2,5,4]`, compute `dp[i]` as the LIS length ending at each i, then deduce the answer.

**Exercise 3 — Tracing `tails`.** For `a=[10,9,2,5,3,7,101,18]`, write `tails` after each element. Identify which steps create a new length and which only improve a tail.

**Exercise 4 — Counterexample.** Run the `tails` algorithm on `a=[2,5,3,4,1]`. What is the final `tails` array? Why can't you conclude this is an increasing subsequence of the input?

**Exercise 5 — Reconstruction.** In the standard example, if the length-4 tail is at index 7 and pointers are `previous[7]=5`, `previous[5]=4`, `previous[4]=2`, `previous[2]=-1`, reconstruct the index sequence and value sequence.

**Exercise 6 — Duplicate elements.** For `a=[1,2,2,3]`, compute the strict LIS length and the non-decreasing subsequence length. Why do the two results differ? Which function should be used: lower bound or upper bound?

**Exercise 7 — Negative numbers.** For `a=[3,4,-1,0,6,2,3]`, find a longest LIS. What is its length?

**Exercise 8 — Proof.** State the `tails[t]` invariant. If `p` is the first index with `tails[p]≥x`, why is replacing `tails[p]` with x safe? When does `length` increase?

**Exercise 9 — Counting LISs.** For `a=[1,3,5,4,7]`, how many LISs exist by index tuple, and how long is each? Why isn't a single `tails` array enough to know the number of ways?

**Exercise 10 — Algorithm choice.** A problem has `n=200000` and only asks for the strict LIS length. Should you consider `O(n²)` or `O(n log n)`? If it additionally asks to return an actual LIS, what extra data must be stored?

**Exercise 11 — Extreme values.** For `a=[Integer.MIN_VALUE,0,Integer.MAX_VALUE]`, what is the LIS length? Why shouldn't you use `tails[mid]-x` to decide the binary search branch?

**Exercise 12 — Dynamic data.** Why can you maintain the LIS length when appending a new value to the end of the sequence with one binary search, yet cannot treat deleting an arbitrary element as a simple "update one `tails` slot" operation?

### Suggested Answers

1. One LIS is `[1,2,3,7]`. It picks indices `0,2,4,5`, non-contiguous; no contiguous segment of the input forms a strictly increasing sequence of length 4.
2. `dp=[1,1,2,3,3]`, answer `3`.
3. `tails` sequentially: `[10]`, `[9]`, `[2]`, `[2,5]`, `[2,3]`, `[2,3,7]`, `[2,3,7,101]`, `[2,3,7,18]`. Length increases at steps where the insertion index equals the old `length`.
4. Final `tails` is `[1,3,4]`. The 1 appears at the end of the input, so it cannot precede 3 and 4 in a subsequence; a valid LIS is `[2,3,4]`.
5. Tracing back `7→5→4→2→-1`, reversing gives indices `[2,4,5,7]` and values `[2,3,7,18]`.
6. Strictly increasing has length `3` with lower bound (first `>=x`); non-decreasing has length `4` with upper bound (first `>x`).
7. Length `4`, e.g. `[-1,0,2,3]` at indices `[2,3,5,6]`.
8. `tails[t]` is the smallest achievable tail of an increasing subsequence of length `t+1` in the processed prefix. Replacing a tail `>=x` with x does not worsen the state; if `p=length`, a new length is achieved.
9. There are **2 LISs** of length 4: `[1,3,5,7]` and `[1,3,4,7]`. `tails` stores only one optimal tail value per length, not the number of ways.
10. Use `tails` + binary search `O(n log n)`. To reconstruct an answer, use `tailIndex` and `previous` to store the origin of states.
11. Length `3`. Subtracting two `int` values can overflow, whereas `<`/`<=` relational comparisons are safe for extreme values.
12. Appending only adds one element at the end and can update from maintained tails. Deleting an earlier element can remove a critical state/link and alter many future choices; there is no simple single-cell `tails` replacement rule for all cases.

## Key Takeaways

LIS is the **longest strictly increasing subsequence, not necessarily contiguous**. The `O(n²)` DP formulation inspects all prefixes ending at each position. To optimize, instead of keeping every subsequence of the same length, we keep only the **smallest possible tail** in `tails`, which stays strictly increasing over its active region. Each element is placed at **`lower_bound`** (first tail `>=x`), taking `O(log n)` per step and `O(n log n)` overall. **`tails` is not necessarily a valid subsequence**; to return an actual LIS, add **`tailIndex` and `previous`**. If the problem asks for **non-decreasing**, switch to **`upper_bound`** (first `>x`). If the problem asks for **counting ways, weights, secondary tie-breaking rules, or dynamic updates**, you must design additional state/algorithms; do not mechanically apply the length-only `tails` version.
