# Designing States by Last Element and Previous State

In **sequence dynamic programming**, many problems ask to choose a subsequence while preserving the original order of elements. We often have to decide: **should a state remember the last chosen element, the current element being considered, or both?**

Choosing the right state meaning makes writing the transition formula natural. Choosing poorly can lose essential information: two subsequences of the same length that **end with two different values** cannot always be extended by the same next element.

This lesson belongs to **Sequence Dynamic Programming**, focusing on designing states by **last element** and **previous state**. The running example is **Longest Increasing Subsequence (LIS)**, the longest strictly increasing subsequence. We will build two state definitions, store predecessor indices to reconstruct solutions, analyze the `O(n²)` approach and the `O(n log n)` speedup, and compare against **maximum-sum increasing subsequence** to see how changing the objective changes how states are computed.

## 1. Problem Specification and Subsequence vs. Subarray

Given an integer array `a` of `n` elements indexed `0` to `n−1`. A **subsequence** is selected by a strictly increasing sequence of indices:

~~~text
0 <= i1 < i2 < ... < ik < n
~~~

Elements do not need to be adjacent in the original array. For `a = [4,1,3,2,5]`, both `[1,3,5]` (indices `[1,2,4]`) and `[1,2,5]` (indices `[1,3,4]`) are valid subsequences.

A **strictly increasing** subsequence adds the condition:

~~~text
a[i1] < a[i2] < ... < a[ik].
~~~

**LIS problem:** find a strictly increasing subsequence with maximum element count `k`. Output may ask only for `k`, or also for the selected indices and values. If `n = 0`, LIS length is defined as `0` and the resulting subsequence is empty.

**Do not confuse with subarray:** a contiguous segment must use consecutive indices; LIS allows skipping positions. For `a = [4,1,3,2,5]`, the LIS has length 3 even though the positions forming it are not adjacent. Sliding-window algorithms for contiguous segments do not automatically apply to subsequences.

**Do not confuse strictly increasing with non-decreasing:** in a strictly increasing sequence, two equal values **cannot** appear consecutively inside a subsequence. For `[2,2,2]`, strict LIS has length 1; non-decreasing subsequence can have length 3.

## 2. Why Is Chosen Subsequence Length Insufficient as State?

Suppose we are considering adding value `x`. We may append `x` to an increasing subsequence only if the **last value** of the existing sequence is less than `x`.

For example, suppose we have two already-chosen subsequences:

- Sequence A = `[1,4]` of length 2, ending in 4.
- Sequence B = `[1,3]` of length 2, ending in 3.

When encountering `x = 4`, we can append it to B to form `[1,3,4]`, but cannot append it to A because 4 is not less than 4. If we stored only **length 2** and discarded the last value/index, those two situations would be falsely merged.

Therefore, to decide whether an element can extend a subsequence, the state must keep **enough information to verify the transition condition**. For LIS on a fixed array, storing the **last index `i`** suffices to determine both value `a[i]` and its position.

This is a general principle: a DP state must distinguish every past history that affects future decisions. Details that do not affect the future can be discarded, yet **extension conditions must never be discarded**.

## 3. Approach 1: `dpEnd[i]` Is the Best Length Ending Exactly at `i`

Define:

~~~text
dpEnd[i] = maximum length of a strictly increasing subsequence
           whose LAST element is forced to be a[i].
~~~

Because every sequence ending at `i` includes `a[i]`, we have the base case **`dpEnd[i] ≥ 1`**, with the simplest candidate being the singleton `[a[i]]`.

For a sequence ending at `i` to have more than one element, its penultimate element must lie at some position `j` satisfying:

~~~text
j < i         (ensures index order is preserved)
a[j] < a[i]   (ensures strict increase)
~~~

If an optimal sequence ending at `j` has length `dpEnd[j]`, appending `a[i]` gives length `dpEnd[j]+1`. Hence:

~~~text
dpEnd[i] = 1 + max(dpEnd[j]) over all j<i with a[j]<a[i].

If no valid j exists, dpEnd[i] = 1.

LIS_length = max(dpEnd[i]) over i=0..n-1,
and LIS_length = 0 when n=0.
~~~

Key insight: **`dpEnd[i]` is the optimal solution among those forced to end at `i`**, not "the LIS of prefix `a[0..i]`". These two definitions differ. When `a[i]` is very small, `dpEnd[i]` may be only 1 even if the best LIS in the prefix is already much longer.

## 4. Example Table and Choosing the Predecessor

Consider `a = [4,1,3,2,5]`. Go sequentially from `i=0` to `4`:

| i | a[i] | Valid `j` with `a[j]<a[i]` | `dpEnd[i]` | `previous[i]` |
| ---: | ---: | --- | ---: | ---: |
| 0 | 4 | None | 1 | −1 |
| 1 | 1 | None | 1 | −1 |
| 2 | 3 | 1 (value 1) | 2 | 1 |
| 3 | 2 | 1 (value 1) | 2 | 1 |
| 4 | 5 | 0,1,2,3 | 3 | 2 |

At `i=4`, there are two candidates of length 3: appending 5 to `[1,3]` or to `[1,2]`. The `O(n²)` implementation below updates only when seeing a **strictly greater** length (not on ties), so it picks `j=2` first and keeps `previous[4]=2`. The reconstructed result has indices `[1,2,4]` and values `[1,3,5]`.

The array's optimal LIS length is **3**. Both `[1,3,5]` and `[1,2,5]` are valid. **If the problem asks for any LIS**, do not enforce lexicographic order or smallest indices unnecessarily; different tie-breaking rules may return different optimal sequences.

Checking `j<i` both preserves subsequence order and gives a valid DP dependency order: when processing `i`, every needed `dpEnd[j]` has already been computed.

## 5. Proof That the Ending-at-`i` Formula Is Correct

We prove by induction on `i`:

**Base case `i=0`:** any increasing subsequence ending at `a[0]` can pick only this element, so `dpEnd[0]=1`.

**Inductive step:** assume `dpEnd[j]` is correct for all `j<i`. Consider any increasing subsequence ending at `i`.

- If the sequence has length 1, it is covered by the base candidate `dpEnd[i]=1`.
- If it has length at least 2, let `j` be the index of its penultimate element. Since it is an increasing subsequence, `j<i` and `a[j]<a[i]`. Dropping `a[i]` leaves an increasing subsequence ending at `j`, whose length cannot exceed `dpEnd[j]`. Hence the original sequence has length at most `dpEnd[j]+1`.
- Conversely, for each valid `j`, appending `a[i]` to an optimal sequence ending at `j` produces a valid sequence of length `dpEnd[j]+1`.

Taking the max over candidates alongside base case 1 yields the exact best length ending at `i`. Every LIS has a final element at some index `i`, so taking the max across all `i` gives the LIS length of the entire array.

Here the **last index** plays two roles: checking the extension condition via `a[i]`, and ensuring dependencies refer strictly to smaller indices.

## 6. Distinguishing Optimal Length from Solution Reconstruction

If only length is needed, the `dpEnd[]` array suffices. Yet if asked to print the elements of an LIS, knowing the number 3 alone does not reveal which positions were chosen.

We additionally store:

~~~text
previous[i] = the index j immediately preceding i in a solution
              achieving dpEnd[i], or -1 if the sequence is just a[i].
~~~

Whenever a better candidate is found via `j`, update both:

~~~text
dpEnd[i] = dpEnd[j] + 1
previous[i] = j
~~~

Once done, find an index `last` with maximum `dpEnd[last]`. Trace backwards from `last` via `previous[last]`, `previous[previous[last]]`, ... until `−1`. Because every `previous[i]` comes from some `j<i`, backward indices strictly decrease and cannot form cycles. Reversing the traced order gives indices and values left-to-right.

**Example:** `last=4 → previous[4]=2 → previous[2]=1 → previous[1]=−1`. Reversing yields `[1,2,4]`, reading `[1,3,5]`.

**Complexity note:** reconstruction takes `O(L)` where `L` is LIS length, at most `O(n)`. Since computing the table already takes `O(n²)`, reconstruction does not change overall time complexity.

## 7. Approach 2: DP by Current Position and Previously Chosen Element

Another model scans left-to-right and decides whether to **skip** or **take** the current element. The natural state has two parameters:

~~~text
F(pos, prev) = maximum length selectable from positions pos..n-1,
               when the last CHOSEN element is at prev.

prev = -1 means no element has been chosen yet.
When prev >= 0, we require prev < pos and a[prev] is the
last value that any subsequent element must exceed.
~~~

At state `(pos, prev)` there are two actions:

1. **Skip:** omit `a[pos]`, transitioning to `F(pos+1, prev)`.
2. **Take:** valid only when `prev=−1` or `a[prev]<a[pos]`. Select `a[pos]`, getting `1 + F(pos+1, pos)`.

Recurrence:

~~~text
F(pos, prev) = max(
    F(pos+1, prev),
    1 + F(pos+1, pos) if prev=-1 or a[prev]<a[pos]
)

F(n, prev) = 0.
Answer = F(0, -1).
~~~

The two parameters `pos` and `prev` serve different purposes:

- `pos` tracks which elements remain eligible later, preventing reuse or reordering;
- `prev` tracks the last chosen element, governing whether the next element can extend it.

This is a **state by previous element**, whereas `dpEnd[i]` in Approach 1 is a **state by the last element of the sequence being built**. Both definitions solve LIS accurately, yet their dependency graphs and reconstruction methods differ.

## 8. Memoization with `prev = −1` and `O(n²)` Analysis

In Java, we use `memo[pos][prev+1]`. Shifting `prev` by +1 safely encodes sentinel `−1` into column 0:

~~~text
prev = -1 -> column 0
prev =  0 -> column 1
prev =  1 -> column 2
...
prev = n-1 -> column n
~~~

Each `(pos,prev)` pair is computed at most once after memoization caches its result. Valid reachable states satisfy **`−1 ≤ prev < pos ≤ n`** (excluding base states that need no caching). The upper-bound table allocation is `n×(n+1)` cells, i.e., **`O(n²)`** memory. Each state performs at most two `O(1)` transitions, giving **`O(n²)`** time for top-down memoization.

**Do not confuse with unmemoized skip/take recursion:** without memoization, different choice paths reach the exact same `(pos,prev)` state and solve it repeatedly. Time can grow exponentially. Memoization is what makes the `O(n²)` state count meaningful.

**Stack cost:** every recursive call increments `pos` by 1; maximum depth is `O(n)`. For large `n`, top-down can hit stack limits even though the `O(n²)` state count and time are accurate. Bottom-up via `dpEnd` avoids recursion stack usage.

**Important when designing memo keys:** `prev` must be an **index**, not confused with "current length" nor assigned a sentinel value that might actually appear as an element in the array. Sentinel `−1` here is an index sentinel, completely independent of `a[i]` values, so it works even when the array contains negative numbers.

## 9. Comparing the Two State Designs

| Criterion | Ending at `i` | Position `pos` + previous element `prev` |
| --- | --- | --- |
| Definition | `dpEnd[i]`: LIS forced to end at `i` | `F(pos,prev)`: longest LIS selectable from suffix starting at `pos` |
| Extension condition | `j<i` and `a[j]<a[i]` | `prev=−1` or `a[prev]<a[pos]` |
| Decision | Choose one `j` before `i` | Skip or Take element at `pos` |
| Base case | Singleton `[a[i]]`, length 1 | `pos=n`, 0 elements left to choose |
| Upper bound on states | `n` | `O(n²)` |
| Work per state | Scan up to `n` prior elements | At most two `O(1)` choices |
| Total time | `O(n²)` | `O(n²)` with memo |
| State memory | `O(n)` for `dpEnd`, `O(n)` for `previous` | `O(n²)` memo + `O(n)` stack |
| Reconstruction | Walk `previous[]` from last index | Save `choice` or compare memo branches |

**Lesson:** fewer states is not always faster if each state examines many transition candidates. Conversely, adding a dimension can make each transition simpler. Complexity analysis must consider **number of states × cost per state**, not table size alone.

If asked to count LISs, pick the lexicographically smallest LIS, or use a different extension rule, you may need extra state, tie-breaking rules, and stored data. Do not directly infer that reconstructed outputs match just because LIS lengths match.

## 10. Invariant for Reconstructing a Valid Subsequence

An implementation returning **indices** `i1,i2,...,ik` must pass at least three checks:

1. Length of the index list equals the reported `k`.
2. **`0 ≤ i1 < i2 < ... < ik < n`** — indices lie in the original array without duplicates.
3. **`a[i1] < a[i2] < ... < a[ik]`** — values are strictly increasing.

These checks only prove the returned sequence is **valid**, not that it is longest. Proving optimality still requires the DP recurrence or comparison against an independent reference solution.

In the Java test suite, a returned sequence is judged right when it is **both valid and matches the brute-force oracle's length**. Two algorithms are not required to print identical index lists, because multiple optimal solutions may exist.

Preserving original indices is also essential when a problem asks for the chosen positions or when each element carries auxiliary payload data. Printing only the increasing values does not uniquely recover which positions were selected when duplicates exist.

## 11. Speeding Up LIS with Optimal Tails and Binary Search

For LIS asking **only for length or any one LIS**, we can reduce time from `O(n²)` to **`O(n log n)`** using a different invariant.

Let `tailIndex[t]` be the index of the element ending an increasing subsequence of length `t+1`, chosen to have the **smallest possible ending value** among all sequences of that length considered so far. The values at `tailIndex[0], tailIndex[1], ...` strictly increase.

Intuition: between two increasing subsequences of the same length, the one with the **smaller ending value** is easier to extend with future elements. We can discard representatives with larger tails **without hurting our ability to achieve maximum LIS length**.

For each element `a[i]`, find the **first slot `t` whose tail value is `≥ a[i]`** (lower bound):

- If `t` equals the current `length`, `a[i]` extends the longest sequence by one.
- If `t` already exists, replace the ending representative of length `t+1` with `a[i]` to keep the tail small.
- If `t>0`, record `previous[i] = tailIndex[t−1]` **before** updating `tailIndex[t]`. This is the predecessor of the new sequence ending at `i`.

Find `t` via `O(log n)` binary search on the ordered tails. Across `n` elements this takes `O(n log n)`; `tailIndex` and `previous` take `O(n)` memory. Afterward, trace back from `tailIndex[length−1]` through `previous[]` to reconstruct an LIS.

**Important note:** `tailIndex[t]` is only the best tail representative at the current moment; the `tailIndex[t]` values across different lengths do not necessarily form a single consistent subsequence chain. For reconstruction, use the **`previous` links recorded at each step**, never simply concatenate `tailIndex` elements.

## 12. Lower Bound, Upper Bound, and Duplicate Rules

For **strictly increasing** LIS, find the first position with **tail `≥ x`**, i.e., lower bound. When `x` equals an old tail, it **replaces that representative** without creating a new length level.

~~~text
a = [2, 2, 2]
Strictly increasing LIS: 1 element
The length-1 tail is updated repeatedly, yet length stays 1.
~~~

If the problem asks for a **non-decreasing** subsequence (equality permitted), the `dpEnd` transition changes to `a[j] ≤ a[i]`, and binary search on tails must find the first slot with **tail `> x`** (upper bound), letting equal elements extend the sequence.

This is not a harmless syntactic tweak. **Strictly increasing** and **non-decreasing** have different valid solution sets. When applying a solution to a specific problem, write down the comparison relation explicitly before picking lower vs. upper bound.

**Negative numbers and `int` extremes:** binary search compares elements directly with `<`, `≥`, without subtracting two `int` values, so comparator subtraction overflow cannot happen. It handles `Integer.MIN_VALUE` and `Integer.MAX_VALUE` properly in signed integer order.

## 13. Variant: Maximum-Sum Increasing Subsequence, Not Longest

Now change the objective: choose a **non-empty strictly increasing subsequence** maximizing the **sum of values**, rather than maximizing element count.

Let `sumEnd[i]` be the maximum sum of an increasing subsequence ending right at `a[i]`. We have:

~~~text
sumEnd[i] = max(
    a[i],
    sumEnd[j] + a[i] for all j<i with a[j]<a[i]
).

Answer = max(sumEnd[i]) over all i, n>0.
~~~

The base case must be **`a[i]`**, not `0` or `1`. When all elements are negative, the answer must still pick at least one element. Examples:

- `a = [9,1,2,3]`: the longest LIS is `[1,2,3]` of length 3 and sum 6, yet **maximum increasing subsequence sum is 9** by picking `[9]` alone.
- `a = [−5,−2,−7]`: maximum sum of a non-empty increasing subsequence is **−2**, not `0`.

Trying to use `dpEnd` (length) to solve maximum sum optimizes the wrong objective. We can keep the **exact same dependency pattern on last element `i`**, while the quantity stored in each state and the base case must change.

In Java, `maxSumIncreasing` uses **`long`** to avoid losing answers if sums overflow `int`. It rejects empty arrays with `IllegalArgumentException`, unlike LIS length which is defined as `0` for empty arrays. That is an intentional contract choice.

## 14. Extending State Thinking to Other Sequence Problems

Many sequence problems are solved by asking: **what does the future need to remember about the last chosen element or prior decision?**

| Problem | Candidate state | Dependency / transition condition |
| --- | --- | --- |
| Longest increasing subsequence | `dpEnd[i]` | `j<i` and `a[j]<a[i]` |
| Maximum-sum increasing subsequence | `sumEnd[i]` | `j<i`, `a[j]<a[i]`, sum instead of length |
| Longest decreasing subsequence | `dpEndDecreasing[i]` | `j<i` and `a[j]>a[i]` |
| Alternating up/down (wiggle) subsequence | `dp[i][sign]` | State also remembers latest up/down direction |
| Subsequence sum modulo `m` | `dp[pos][remainder]` | State remembers remainder after take/skip |
| Subsequence with constraint on last element | `dp[pos][previousIndex][constraint]` | Need extra limit or related tracking |
| Longest path in a DAG | `dp[v]` | Each valid edge connects a predecessor state |
| Contiguous segment with adjacent pair rule | `dpEnd[i]` or `dp[i][lastType]` | Constraint **only on adjacent elements** of the segment |

Not every sequence problem needs the entire prefix remembered. If only the last value and a small auxiliary condition govern valid next actions, many histories collapse into one state.

Still, never merge two histories with **different extension capabilities**. For instance, an alternating-sign wiggle subsequence needs to remember the direction of the most recent step; remembering only the last index is insufficient without knowing direction state.

**Watch problem type:** subsequences allow skipping elements, whereas contiguous segments can have a different recurrence extending solely from the immediately adjacent index. Sharing the word "sequence" does not mean the same transition formula applies.

## 15. Complete Java 17+ Program

The code below provides:

- **`lisEndingAt`:** `O(n²)` DP by ending element `i`; returns length, original index list, and values of an LIS.
- **`lisPreviousState`:** top-down memoization by `(position, previousIndex)`, returning LIS length to illustrate previous-chosen state.
- **`lisBinarySearch`:** `O(n log n)` LIS using optimal tail representatives and `previous[]` to return a valid LIS.
- **`maxSumIncreasing`:** maximizes sum of a non-empty strictly increasing subsequence, using `long`.
- **`verify`:** tests the methods above against a subset-enumerating oracle and validates returned subsequences.

Contract: input array is non-null and unmodified. For LIS, an empty array has length 0 and empty index/value arrays; for non-empty maximum sum, an empty array is rejected. For a record holding `int[]` in a teaching program, accessors expose arrays that callers could mutate; in production APIs, defensive copying or immutable structures can prevent accidental mutation.

Save all code into file **SequenceDpStates.java**:

~~~java
import java.util.Arrays;

public final class SequenceDpStates {
    public record LisResult(int length, int[] indices, int[] values) { }

    private SequenceDpStates() {
    }

    private static void requireArray(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
    }

    private static LisResult buildResult(int[] a, int[] previous,
                                         int last, int length) {
        int[] indices = new int[length];
        int[] values = new int[length];
        int at = last;
        for (int k = length - 1; k >= 0; k--) {
            indices[k] = at;
            values[k] = a[at];
            at = previous[at];
        }
        return new LisResult(length, indices, values);
    }

    public static LisResult lisEndingAt(int[] a) {
        requireArray(a);
        int n = a.length;
        int[] best = new int[n];
        int[] previous = new int[n];
        Arrays.fill(previous, -1);
        int longest = 0;
        int last = -1;

        for (int i = 0; i < n; i++) {
            best[i] = 1;
            for (int j = 0; j < i; j++) {
                if (a[j] < a[i] && best[j] + 1 > best[i]) {
                    best[i] = best[j] + 1;
                    previous[i] = j;
                }
            }
            if (best[i] > longest) {
                longest = best[i];
                last = i;
            }
        }
        return buildResult(a, previous, last, longest);
    }

    public static int lisPreviousState(int[] a) {
        requireArray(a);
        int n = a.length;
        int[][] memo = new int[n][n + 1];
        for (int[] row : memo) {
            Arrays.fill(row, -1);
        }
        return solve(a, 0, -1, memo);
    }

    private static int solve(int[] a, int position, int previousIndex,
                             int[][] memo) {
        if (position == a.length) {
            return 0;
        }
        int key = previousIndex + 1;
        if (memo[position][key] != -1) {
            return memo[position][key];
        }

        int skip = solve(a, position + 1, previousIndex, memo);
        int take = 0;
        if (previousIndex == -1 || a[previousIndex] < a[position]) {
            take = 1 + solve(a, position + 1, position, memo);
        }
        int result = Math.max(skip, take);
        memo[position][key] = result;
        return result;
    }

    public static LisResult lisBinarySearch(int[] a) {
        requireArray(a);
        int n = a.length;
        int[] tailIndex = new int[n];
        int[] previous = new int[n];
        Arrays.fill(previous, -1);
        int length = 0;

        for (int i = 0; i < n; i++) {
            int lo = 0;
            int hi = length;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (a[tailIndex[mid]] < a[i]) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            int slot = lo;
            if (slot > 0) {
                previous[i] = tailIndex[slot - 1];
            }
            tailIndex[slot] = i;
            if (slot == length) {
                length++;
            }
        }
        return buildResult(a, previous,
                length == 0 ? -1 : tailIndex[length - 1], length);
    }

    public static long maxSumIncreasing(int[] a) {
        requireArray(a);
        if (a.length == 0) {
            throw new IllegalArgumentException("nonempty array required");
        }

        long[] best = new long[a.length];
        long answer = Long.MIN_VALUE;
        for (int i = 0; i < a.length; i++) {
            best[i] = a[i];
            for (int j = 0; j < i; j++) {
                if (a[j] < a[i]) {
                    best[i] = Math.max(best[i], best[j] + a[i]);
                }
            }
            answer = Math.max(answer, best[i]);
        }
        return answer;
    }

    private static int bruteLis(int[] a) {
        int result = 0;
        for (int mask = 1; mask < (1 << a.length); mask++) {
            int last = -1;
            int count = 0;
            boolean valid = true;
            for (int i = 0; i < a.length; i++) {
                if ((mask & (1 << i)) != 0) {
                    if (last >= 0 && a[last] >= a[i]) {
                        valid = false;
                        break;
                    }
                    last = i;
                    count++;
                }
            }
            if (valid) {
                result = Math.max(result, count);
            }
        }
        return result;
    }

    private static long bruteMaxSum(int[] a) {
        long best = Long.MIN_VALUE;
        for (int mask = 1; mask < (1 << a.length); mask++) {
            int last = -1;
            long sum = 0L;
            boolean valid = true;
            for (int i = 0; i < a.length; i++) {
                if ((mask & (1 << i)) != 0) {
                    if (last >= 0 && a[last] >= a[i]) {
                        valid = false;
                        break;
                    }
                    last = i;
                    sum += a[i];
                }
            }
            if (valid) {
                best = Math.max(best, sum);
            }
        }
        return best;
    }

    private static void checkWitness(int[] a, LisResult result,
                                     int expected) {
        if (result.length() != expected
                || result.indices().length != expected
                || result.values().length != expected) {
            throw new AssertionError("incorrect witness length");
        }
        int previousIndex = -1;
        for (int k = 0; k < expected; k++) {
            int i = result.indices()[k];
            if (i <= previousIndex || i < 0 || i >= a.length
                    || result.values()[k] != a[i]
                    || (k > 0 && result.values()[k - 1] >= a[i])) {
                throw new AssertionError("invalid witness");
            }
            previousIndex = i;
        }
    }

    private static void checkOne(int[] a) {
        int[] copy = a.clone();
        int expected = bruteLis(a);
        LisResult quadratic = lisEndingAt(a);
        LisResult fast = lisBinarySearch(a);
        if (lisPreviousState(a) != expected) {
            throw new AssertionError("top-down LIS mismatch");
        }
        checkWitness(a, quadratic, expected);
        checkWitness(a, fast, expected);

        if (a.length > 0 && maxSumIncreasing(a) != bruteMaxSum(a)) {
            throw new AssertionError("maximum-sum mismatch");
        }
        if (!Arrays.equals(a, copy)) {
            throw new AssertionError("input modified");
        }
    }

    private static void verify() {
        int[] alphabet = {-2, -1, 0, 1, 2};
        int checked = 0;
        for (int n = 0; n <= 6; n++) {
            int combinations = 1;
            for (int i = 0; i < n; i++) {
                combinations *= alphabet.length;
            }
            for (int code = 0; code < combinations; code++) {
                int[] a = new int[n];
                int remaining = code;
                for (int i = 0; i < n; i++) {
                    a[i] = alphabet[remaining % alphabet.length];
                    remaining /= alphabet.length;
                }
                checkOne(a);
                checked++;
            }
        }

        checkOne(new int[] {
            Integer.MAX_VALUE, Integer.MIN_VALUE, 0,
            Integer.MAX_VALUE
        });
        checkOne(new int[] {1, 2, 3, 4, 5, 6, 7});
        checkOne(new int[] {7, 6, 5, 4, 3, 2, 1});
        checkOne(new int[] {4, 4, 4, 4, 4});

        System.out.println("Verified " + checked + " generated arrays: PASS");
        System.out.println("Additional edge arrays: PASS");
    }

    public static void main(String[] args) {
        int[] a = {4, 1, 3, 2, 5};
        LisResult quadratic = lisEndingAt(a);
        LisResult fast = lisBinarySearch(a);

        System.out.println("LIS length = " + quadratic.length());
        System.out.println("LIS indices = "
                + Arrays.toString(quadratic.indices()));
        System.out.println("LIS values = "
                + Arrays.toString(quadratic.values()));
        System.out.println("Fast LIS length = " + fast.length());
        System.out.println("Fast LIS values = "
                + Arrays.toString(fast.values()));
        System.out.println("Previous-state length = " + lisPreviousState(a));
        System.out.println("Strict duplicates = "
                + lisEndingAt(new int[] {2, 2, 2}).length());
        System.out.println("Empty LIS length = "
                + lisEndingAt(new int[0]).length());
        System.out.println("Max-sum [9,1,2,3] = "
                + maxSumIncreasing(new int[] {9, 1, 2, 3}));
        System.out.println("Max-sum negatives = "
                + maxSumIncreasing(new int[] {-5, -2, -7}));

        verify();
    }
}
~~~

Compile and run:

~~~bash
javac SequenceDpStates.java
java SequenceDpStates
~~~

Exact verified output:

~~~text
LIS length = 3
LIS indices = [1, 2, 4]
LIS values = [1, 3, 5]
Fast LIS length = 3
Fast LIS values = [1, 2, 5]
Previous-state length = 3
Strict duplicates = 1
Empty LIS length = 0
Max-sum [9,1,2,3] = 9
Max-sum negatives = -2
Verified 19531 generated arrays: PASS
Additional edge arrays: PASS
~~~

The two lines `LIS values` and `Fast LIS values` differ while both have length 3, demonstrating that the problem permits **multiple valid optimal solutions**. One solution must never be marked wrong simply because its index chain differs from another valid solution.

## 16. Independent Testing: Do Not Compare Only Two DP Implementations

The `verify` method generates all arrays of length 0 to 6 from the 5-value set `{-2,−1,0,1,2}`. Array count:

~~~text
5^0 + 5^1 + 5^2 + 5^3 + 5^4 + 5^5 + 5^6
= 1 + 5 + 25 + 125 + 625 + 3125 + 15625
= 19531 arrays.
~~~

For each array, the program:

1. Enumerates all **index subsets** via bitmask (only for small `n`), filters those forming strictly increasing subsequences, and takes the maximum length as an independent oracle.
2. Compares `lisPreviousState` length against the oracle.
3. Checks that `lisEndingAt` and `lisBinarySearch` achieve the same optimal length, and validates that indices lie in bounds, follow original order, and have strictly increasing values.
4. If non-empty, compares `maxSumIncreasing` against an oracle enumerating all non-empty increasing subsequences and taking maximum sum.
5. Confirms none of the functions mutate the input array.

It then checks boundary arrays containing `Integer.MIN_VALUE` and `Integer.MAX_VALUE`, sorted ascending, sorted descending, and all-equal elements. The checks **do not** require both algorithms to reconstruct the exact same index list.

The bitmask oracle costs **`O(n2^n)`** per small array when scanning `n` positions per mask; it serves for verification, **not as a proposed solution for large `n`**. `PASS` reflects only the tested cases and does not replace the inductive proof over states.

## 17. Complexity of the Approaches

| Algorithm | State / auxiliary data | Transition or search cost | Time | Auxiliary memory |
| --- | --- | --- | --- | --- |
| LIS by `dpEnd[i]` | `n` length states | Each `i` scans up to `i` earlier indices | `O(n²)` | `O(n)` including `best` and `previous` |
| LIS by `(pos,prev)` memo | `O(n²)` valid states | Skip/Take, each transition `O(1)` | `O(n²)` | `O(n²)` memo + `O(n)` stack |
| LIS using tails + binary search | At most `n` tail values | Binary search `O(log n)` per element | `O(n log n)` | `O(n)` for `tailIndex`, `previous` |
| Maximum-sum increasing subsequence | `n` `sumEnd` states | Each `i` scans up to `i` earlier indices | `O(n²)` | `O(n)` |

For ending-at-`i` DP, the total number of `j<i` pairs checked is `0+1+2+...+(n−1)=n(n−1)/2`, explaining the `O(n²)` bound. `O(n)` reconstruction does not raise the asymptotic order.

For `(pos,prev)` memoization, each state is computed once with at most two branches; quadratic `O(n²)` table memory can become a bottleneck before `n` is even large enough for `O(n²)` time to be unacceptable.

With the `tails` approach, **replacing a representative** is not overwriting the `dpEnd` table. We use a new invariant to discard most `j` options and keep only the optimal tail per length; you must prove separately that keeping a smaller tail never loses the ability to achieve a longer LIS.

## 18. Common Mistakes When Choosing States and Reconstructing Solutions

1. **Storing only prefix length instead of last element.** Best length of a prefix is not enough to decide whether `a[i]` can be appended.
2. **Confusing subsequence with contiguous segment.** Checking only `a[i−1]` in LIS misses valid `j` further back.
3. **Forgetting `j<i`.** Picking a later element then stepping backward is no longer a valid subsequence.
4. **Using `≤` instead of `<`.** Non-decreasing and strictly increasing are different problems; `[2,2,2]` exposes this immediately.
5. **Initializing `dpEnd[i]=0`.** A single-element sequence ending at `i` already has length 1.
6. **Taking only `dpEnd[n−1]`.** The best LIS can end before the last element; take `max` across all `i`.
7. **Omitting `previous` when an actual sequence is needed.** Length numbers alone cannot be turned directly into indices.
8. **Tracing back and forgetting to reverse order.** `previous` walks from the last element to the first.
9. **Confusing sentinel `−1` with negative data.** The sentinel is an index, not an array value.
10. **Wrong memo key:** using `(pos,length)` instead of `(pos,previousIndex)` merges histories with different extension conditions.
11. **Using memo with wrong base case.** `F(n,prev)=0` because no elements remain; do not return `1`.
12. **Using upper bound for strict LIS.** On equal elements, upper bound counts invalid extensions.
13. **Concatenating all current `tailIndex` entries directly.** Tail representatives of different lengths do not necessarily form a single chain; use `previous`.
14. **Assuming two LISs must look identical.** With multiple optimal solutions, correctness means optimal length plus valid index/value conditions.
15. **Changing objective while keeping wrong state.** LIS length does not mean maximum sum, especially with negative numbers or large values.
16. **Ignoring top-down stack depth.** `O(n²)` states do not prevent `O(n)` recursion depth from causing `StackOverflowError`.
17. **Mutating the original array during reconstruction.** Sorting the input before computing LIS breaks subsequence index order.
18. **Validating with only a few favorable examples.** Test empty, duplicates, increasing, decreasing, negatives, and `int` extremes.

## 19. Workflow for Designing Last-Element Sequence DP

A reusable checklist for many problems:

1. **Define the selected sequence precisely:** contiguous or not; index order; `<`, `≤`, `>`, or other relation.
2. **Identify minimal past information:** last element, last index, direction changes, accumulated value, or constraint state.
3. **State each DP cell's meaning in a full sentence:** don't just name `dp[i]`; say which candidate solutions it optimizes over.
4. **Write base cases aligned with the objective:** singleton length is 1, singleton sum is `a[i]`, exhausted suffix may return 0.
5. **List all valid predecessors:** for LIS, `j<i` and `a[j]<a[i]`, or Skip/Take on `(pos,prev)`.
6. **Prove nothing is missed or invalidly counted:** every valid solution corresponds to a valid predecessor, and extending a sub-optimum yields a valid solution.
7. **Choose evaluation order:** `i` ascending for `dpEnd`, or `pos` advancing with memoization top-down.
8. **Include per-state work:** `n` states scanning up to `n` predecessors is still `O(n²)`.
9. **Design reconstruction:** record `previous`/`choice` on updates, rather than guessing the sequence from lengths alone.
10. **If optimizing, restate the invariant:** the `tails` method relies on "smallest tail per length", not simply compressing `dpEnd`.
11. **Test with a small oracle:** check length, sequence validity, original indices, and strict/non-decreasing rules.
12. **Check extra requirements:** tie-breaking order, counting solutions, outputting multiple optimal sequences, overflow, and memory.

## 20. Self-Practice Exercises and Review Questions

**Exercise 1 — Build the table:** for `a = [5,2,6,3,4,7]`, write `dpEnd[i]` and `previous[i]` at each index. Reconstruct an LIS. Explain why knowing only the longest LIS of the prefix is insufficient.

**Exercise 2 — Change the relation:** replace strictly increasing with non-decreasing. Update the `dpEnd` formula, the Take condition in `F(pos,prev)`, and the `tails` binary search. Test with `[2,2,2]` and `[1,1,2]`.

**Exercise 3 — Top-down memoization:** hand-trace all `F(pos,prev)` states invoked on `[3,1,2]`. Separate Skip and Take branches and mark repeated states to see the benefit of memoization.

**Exercise 4 — Maximum sum:** for `[9,1,2,3]`, build the `sumEnd` table and compare with `dpEnd`. For `[−5,−2,−7]`, prove why `−2` must be returned instead of `0` when the sequence is non-empty.

**Exercise 5 — `tails` reconstruction:** for `[4,1,3,2,5]`, trace `tailIndex` and `previous` after each update. Explain why the fast version can yield `[1,2,5]` while the `O(n²)` version gives `[1,3,5]`.

**Exercise 6 — Counting LISs:** extend `dpEnd[i]` with the count of optimal sequences ending at `i`. Describe how to sum counts when different `j`s achieve the same optimal length, how sequences are counted by **index tuple**, and when modulo is needed to prevent overflow.

**Exercise 7 — Last element and trend direction:** design states for a *wiggle* subsequence (differences between adjacent selected elements must alternate positive and negative). Explain why storing only subsequence length is insufficient and why the last step's direction must be remembered.

**Self-check:** why is `previous[i]` an **index** rather than just a value? Why do `dpEnd[i]` and `F(pos,prev)` have different numbers of states yet return the same LIS length? Why does reducing time from `O(n²)` to `O(n log n)` require a new invariant on tail values?

**Conclusion:** when designing sequence DP, determine **what property of the last chosen element still constrains future choices**. Ending-at-`i` state computes best length or sum for each endpoint; `(pos,prev)` state models take/skip decisions directly. Saving predecessor indices enables reconstruction, while the smallest-tail invariant opens the path to faster LIS. Mastering **state meaning → extension condition → transition formula → evaluation order → reconstruction** matters far more than memorizing a single formula.
