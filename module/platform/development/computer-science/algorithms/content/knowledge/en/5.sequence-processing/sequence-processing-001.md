# Single-Pass Scan with Accumulated State

## 1. Core Idea

Many sequence processing problems do not require storing all intermediate results or repeatedly scanning elements. We can scan from left to right, visiting **each element exactly once**, while maintaining a compact summary of the prefix seen so far. That information is called **accumulated state**.

For example, to find the sum, minimum value, maximum value, and number of even elements in a sequence, at the moment we read a new element `x`, we only need to update:

- `total` ← `total + x`;
- `minimum` ← `min(minimum, x)`;
- `maximum` ← `max(maximum, x)`;
- `evenCount` ← `evenCount + 1` if `x` is even.

There is no need to create an intermediate sum array. After reading `n` elements, the state holds the final result.

Visualizing the processing flow:

~~~text
Sequence:      x0        x1        x2                 x(n-1)
               |         |         |                     |
State:       S0 -> update(S0,x0) -> ... -> update(...,x(n-1))
                                                   |
                                                   v
                                                 Result
~~~

This is commonly called a **single pass**, **one-pass scan**, **running accumulation**, or **fold/reduce** when the update operation has the appropriate form. The key point is not merely having a single `for` loop, but knowing how to **keep enough information about the past** to process the future without re-reading what has already been passed.

## 2. Input, Output, and State Contract

Before designing the scan, determine:

1. **Input:** what type does the sequence hold, how many elements `n`, does order matter, can it be empty or `null`, can the data contain duplicates or negative numbers?
2. **Output:** is a single number, an index, a half-open range `[l, r)`, a set of values, or multiple statistics needed? If there are multiple equally good solutions, which one should be chosen?
3. **State:** after scanning the prefix `a[0..i)`, what do we need to know to process `a[i]` without going back?
4. **Initialization:** what is the state before any element is seen, or after the first element?
5. **State transition:** given a new value `x`, how is the state updated?
6. **Invariant:** after each step, what exact meaning must each variable in the state hold?
7. **Termination:** which variable is the final answer, and is any conversion or extra check needed?

Simple formal definition: $S_0$ is the initial state, and for `i` from `0` to `n - 1`,

~~~text
S(i+1) = update(S(i), a[i])
answer = finish(S(n))
~~~

If the number of operations in `update` and `finish` is O(1), the time complexity is O(n); if the state has a fixed number of variables, the auxiliary space is O(1). **A single loop does not automatically guarantee O(n)**: if each update sorts, copies, or scans the entire prefix again, total time can exceed O(n).

For online processing, elements may arrive one by one without knowing the entire sequence in advance. A single-pass algorithm with small memory is often well-suited for data streams; however, not every problem can be answered accurately using a fixed number of variables.

## 3. Basic Example: Accumulating Multiple Statistics

Given a non-null, non-empty sequence `a`. Return the sum, minimum element, maximum element, number of even elements, and the first index of an even element (or `-1` if none exists).

A sufficient state consists of:

| Variable | Meaning after reading at least one element |
| --- | --- |
| `sum` | Sum of values in the prefix read so far |
| `min` | Minimum value in the prefix |
| `max` | Maximum value in the prefix |
| `evenCount` | Number of even elements in the prefix |
| `firstEvenIndex` | Smallest index with an even element; `-1` if none encountered yet |
| `i` | Index of the element currently being processed |

Use a `long` sum so 32-bit integer overflow does not occur when adding many `int` elements. Initialize `min` and `max` from the first element, not to `0`: if the array contains only positive numbers, `min = 0` would be wrong; if the array contains only negative numbers, `max = 0` would be wrong.

~~~text
sum = 0
min = a[0]
max = a[0]
evenCount = 0
firstEvenIndex = -1

for i = 0 .. n-1:
    x = a[i]
    sum = sum + x
    min = min(min, x)
    max = max(max, x)
    if x is even:
        evenCount = evenCount + 1
        if firstEvenIndex == -1:
            firstEvenIndex = i
~~~

Example with `a = [3, −2, 5, −7, 4, 4, −1]`:

| Step | x | sum | min | max | evenCount | firstEvenIndex |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 3 | 3 | 3 | 3 | 0 | −1 |
| 1 | −2 | 1 | −2 | 3 | 1 | 1 |
| 2 | 5 | 6 | −2 | 5 | 1 | 1 |
| 3 | −7 | −1 | −7 | 5 | 1 | 1 |
| 4 | 4 | 3 | −7 | 5 | 2 | 1 |
| 5 | 4 | 7 | −7 | 5 | 3 | 1 |
| 6 | −1 | 6 | −7 | 5 | 3 | 1 |

The output is sum `6`, min `−7`, max `5`, three even numbers, and the first even index is `1` (0-based). One pass suffices to compute all five quantities simultaneously; five separate loops are unnecessary.

**Invariant:** after finishing position `i`, `sum` equals `a[0] + ... + a[i]`; `min`/`max` are the exact extrema of `a[0..i]`; `evenCount` accurately counts the even elements in `a[0..i]`; `firstEvenIndex` is the smallest index satisfying the condition in the prefix or `−1`. The update based on the old values and `a[i]` preserves each clause, so when `i = n − 1`, these are the statistics of the entire sequence.

## 4. State Design: Enough Information, Minimal Redundancy

To find a good state, ask: "If I cannot look back at elements already passed, what do I need to remember to make decisions when encountering the next element?"

Some common patterns:

| Problem | Accumulated state | Update upon seeing `x` | Auxiliary space |
| --- | --- | --- | --- |
| Total sum of sequence | `sum` | `sum += x` | O(1) |
| Count elements satisfying condition P | `count` | If `P(x)` then `count++` | O(1) |
| Minimum value and its first position | `min`, `index` | If `x < min` then record `min`, `index` | O(1) |
| Arithmetic mean | `long sum`, `count` | `sum += x; count++`, then divide at the end | O(1), with `int` and bounded sum |
| Longest contiguous increasing subarray | `currentLength`, `bestLength`, `previous` | Compare `x` with `previous`, increment or reset `currentLength` | O(1) |
| Maximum contiguous subarray sum | `bestEndingHere`, `bestSoFar` | Extend or restart the segment ending at `x` | O(1) |
| Frequency of each distinct value | Key-based count map | Increment the counter for `x` | O(k) for `k` distinct keys |

**Not every state uses O(1) space.** For the frequency of unknown values, a `Map` can grow to O(k), where `k ≤ n`. If all prefix sums must be stored to quickly answer many range queries `[l, r)`, we usually build a `prefixSum` array using O(n) space. If only the total sum or a running sum is needed, a single `sum` variable in O(1) suffices.

**Do not keep too little information:** storing only the sum is insufficient to find the position of the first even number; you must add the first index or equivalent information. Conversely, storing the entire prefix when only the sum is needed is wasteful. Designing state means finding a summary of the past that is **sufficient to preserve future decisions**.

## 5. A More Complex Case: Maximum Contiguous Subarray Sum

Problem: given a non-empty `int` array, find a **contiguous, non-empty subarray** with the largest sum. Return the sum and the half-open bounds `[from, toExclusive)`, meaning the last element is `toExclusive − 1`.

A naive approach might try every start/end pair and sum each subarray, taking up to O(n³). Using prefix sums, each subarray sum can be computed in O(1) after preprocessing, testing O(n²) pairs. However, we can do better in a single pass by **deciding whether to extend or discard the segment ending at the previous element**.

Let:

- `endingSum`: the maximum sum of a non-empty subarray **ending exactly at `i`**;
- `endingStart`: the starting index of that corresponding subarray;
- `bestSum`: the maximum sum of all subarrays completely contained within the prefix `a[0..i]`;
- `bestFrom`, `bestTo`: the bounds of the subarray achieving `bestSum`.

For the current element `x = a[i]`, every subarray ending at `i` falls into exactly one of two cases:

1. Start fresh at `i`, with sum `x`.
2. Append `x` to a subarray ending at `i − 1`; the best such choice has the previous `endingSum`, yielding `endingSum + x`.

Thus the state transition equations for Kadane's algorithm are:

~~~text
bestEndingAt(i) = max(a[i], bestEndingAt(i-1) + a[i])
bestInPrefix(i) = max(bestInPrefix(i-1), bestEndingAt(i))
~~~

The initial values at `i = 0` are all based on `a[0]`. Do not initialize `bestSum = 0` if **empty subarrays are not allowed**: for `[−6, −2, −5]`, the answer must be `−2`, not `0`.

To ensure deterministic results when multiple subarrays have the same sum, the example below specifies:

- When two choices have the same sum **and the same ending position**, keep the one starting earlier (extend the previous segment).
- When multiple optimal segments end at different positions, keep the one found earlier (earliest ending position).

These tie-breaking rules are part of the output contract; if a system requires prioritizing the shortest segment or the globally smallest starting index, both the rules and tests must be updated.

### Hand-Traced Example

With `a = [3, −2, 5, −7, 4, 4, −1]`:

| i | x | endingSum | Segment ending at `i` | bestSum | Best segment `[from, to)` |
| ---: | ---: | ---: | --- | ---: | --- |
| 0 | 3 | 3 | `[0, 1)` | 3 | `[0, 1)` |
| 1 | −2 | 1 | `[0, 2)` | 3 | `[0, 1)` |
| 2 | 5 | 6 | `[0, 3)` | 6 | `[0, 3)` |
| 3 | −7 | −1 | `[0, 4)` | 6 | `[0, 3)` |
| 4 | 4 | 4 | `[4, 5)` | 6 | `[0, 3)` |
| 5 | 4 | 8 | `[4, 6)` | 8 | `[4, 6)` |
| 6 | −1 | 7 | `[4, 7)` | 8 | `[4, 6)` |

The result is sum **8**, with segment `[4, 6)` containing the two elements `4, 4`. Just like basic statistics, only a few variables need to be updated as each element passes by.

## 6. Runnable Java 17+ Implementation

Save the entire program below to the file **OnePassAccumulator.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class OnePassAccumulator {
    private OnePassAccumulator() {}

    record Summary(
            long sum,
            int min,
            int max,
            int evenCount,
            int firstEvenIndex) {}

    record BestSlice(long sum, int from, int toExclusive) {}

    /**
     * Requires a non-null, non-empty array.
     * Computes all statistics in one pass without modifying input.
     */
    static Summary summarize(int[] values) {
        Objects.requireNonNull(values, "values");
        if (values.length == 0) {
            throw new IllegalArgumentException("array must not be empty");
        }

        long sum = 0L;
        int min = values[0];
        int max = values[0];
        int evenCount = 0;
        int firstEvenIndex = -1;

        for (int i = 0; i < values.length; i++) {
            int x = values[i];
            sum += x;
            if (x < min) {
                min = x;
            }
            if (x > max) {
                max = x;
            }
            if (x % 2 == 0) {
                evenCount++;
                if (firstEvenIndex == -1) {
                    firstEvenIndex = i;
                }
            }
        }
        return new Summary(sum, min, max, evenCount, firstEvenIndex);
    }

    /**
     * Requires a non-null, non-empty array.
     * Finds a non-empty maximum-sum contiguous slice [from, toExclusive).
     * Keeps the earliest finishing optimal slice; for the same finish,
     * keeps the earliest start. Does not modify input.
     */
    static BestSlice maxSubarray(int[] values) {
        Objects.requireNonNull(values, "values");
        if (values.length == 0) {
            throw new IllegalArgumentException("array must not be empty");
        }

        long endingSum = values[0];
        long bestSum = values[0];
        int endingStart = 0;
        int bestFrom = 0;
        int bestTo = 1;

        for (int i = 1; i < values.length; i++) {
            long extended = endingSum + values[i];

            if (extended >= values[i]) {
                endingSum = extended;    // Keep earlier start on a tie.
            } else {
                endingSum = values[i];  // Start a new segment at i.
                endingStart = i;
            }

            if (endingSum > bestSum) {
                bestSum = endingSum;
                bestFrom = endingStart;
                bestTo = i + 1;
            }
        }
        return new BestSlice(bestSum, bestFrom, bestTo);
    }

    public static void main(String[] args) {
        int[] values = {3, -2, 5, -7, 4, 4, -1};

        System.out.println("Summary: " + summarize(values));
        System.out.println("Best: " + maxSubarray(values));
        System.out.println("All negative: "
                + maxSubarray(new int[] {-6, -2, -5}));
        System.out.println("Large sum: "
                + summarize(new int[] {
                    Integer.MAX_VALUE, Integer.MAX_VALUE
                }).sum());
        System.out.println("Unchanged: " + Arrays.toString(values));
    }
}
~~~

Compile and run:

~~~bash
javac OnePassAccumulator.java
java OnePassAccumulator
~~~

Expected exact stdout on Java 17+:

~~~text
Summary: Summary[sum=6, min=-7, max=5, evenCount=3, firstEvenIndex=1]
Best: BestSlice[sum=8, from=4, toExclusive=6]
All negative: BestSlice[sum=-2, from=1, toExclusive=2]
Large sum: 4294967294
Unchanged: [3, -2, 5, -7, 4, 4, -1]
~~~

Java `record` types automatically provide a `toString` representation using the record name and component names, which is why the `Summary[...]` and `BestSlice[...]` lines print as shown above. The `Large sum` example uses two `Integer.MAX_VALUE` (`2,147,483,647`) values; the sum `4,294,967,294` exceeds the `int` limit but fits in `long`. By using `long` from the start, no `int` addition overflows before type conversion.

**Note on pass count:** each call to `summarize` or `maxSubarray` scans the array exactly once. In `main`, the two methods are called separately for demonstration, so to compute **both types of results**, the program scans the array twice. If an application needs both at the same time and wants strictly one pass overall, the state variables can be merged and updated in a single loop; do not confuse "each algorithm is single-pass" with "the whole program is single-pass".

## 7. Why Is the Algorithm Correct?

### 7.1. Invariant for Statistics

After processing elements `0` through `i`:

- `sum` is the exact sum of those elements in `long`;
- `min`/`max` are the extrema of the non-empty prefix;
- `evenCount` is the number of values divisible by `2` with remainder `0`;
- `firstEvenIndex` is the first position with an even value, or `−1` if none has appeared yet.

Before the loop, `sum`, `evenCount`, and `firstEvenIndex` match the empty prefix; `min`/`max` are initialized to `a[0]` to avoid incorrect initialization with negative/positive numbers. Each update preserves the exact meaning of its variable. Induction on `i` shows that at the end of the sequence, the variables match the required outputs exactly.

### 7.2. Invariant for Kadane's Algorithm

After processing `a[i]`:

1. `endingSum` equals the **maximum value** among all non-empty subarrays ending at `i`; `endingStart` is a starting point achieving this value according to the tie-breaking rule.
2. `bestSum` equals the **maximum value** among all non-empty subarrays contained in `a[0..i]`; `[bestFrom, bestTo)` is an actual subarray achieving that sum.

**Base case `i = 0`:** there is only one non-empty subarray `[0, 1)` with sum `a[0]`, so both clauses hold.

**Inductive step:** any subarray ending at `i` either consists solely of `a[i]`, or is a subarray ending at `i − 1` extended by `a[i]`. By the prior invariant, the best extension choice has sum `endingSum(old) + a[i]`. Taking the maximum of the two cases yields the correct new `endingSum`. The new `bestSum` equals the maximum between the best result in the previous prefix and the best result ending at `i`, so it is also correct. Updating only when the value is strictly better preserves the stated tie-breaking rule.

**Termination:** index `i` increases by one up to `n − 1`, and the loop terminates after `n − 1` iterations starting from the second element. The invariant at the end of the sequence guarantees the optimal result over the entire array. This argument establishes both correctness and termination, rather than merely checking a few examples.

## 8. Time and Space Analysis

With `n = values.length > 0`:

| Algorithm | Loop read count | Time | Auxiliary space |
| --- | --- | --- | --- |
| `summarize` | `n` elements | Θ(n) | Θ(1) |
| `maxSubarray` | `n` elements total (first element read during initialization) | Θ(n) | Θ(1) |
| Combining both states in one loop | `n` elements | Θ(n) | Θ(1) |

Each step performs a finite number of additions, comparisons, assignments, and parity checks, independent of `n`. Under the RAM model with O(1) array access, the entire operation is linear. Creating the result record is O(1), and the space of the input array itself is not counted toward auxiliary space.

If we need the `min` or `max` of **an arbitrary array** with no preprocessing information, in principle all `n` values must be examined in the worst case: any unread value could be a new extremum. Thus a linear single-pass scan matches the Ω(n) lower bound for this task in the element-access model.

**A single pass does not mean real-time stream processing always has low latency.** Actual runtime also depends on data size, cache, I/O reads, JVM behavior, and update cost. The Θ(n) statement describes the growth rate with `n` under the chosen assumptions, not a fixed number of milliseconds.

## 9. Boundary Conditions to Decide Upfront

- **Empty array:** sum and counts can be defined as `0`, whereas `min`/`max` and non-empty subarrays do not exist. In the contract of the two Java methods above, any empty array throws `IllegalArgumentException`. If an API must accept empty arrays, change the return type or output convention consistently, such as `Optional` for `min`/`max`.
- **Null array:** the code uses `Objects.requireNonNull`, so it throws `NullPointerException`. This behavior is explicitly distinct from an empty array.
- **All negative numbers:** Kadane initializes from `a[0]`, so it selects the largest negative element (closest to `0`), e.g., `[−6, −2, −5]` returns `−2`.
- **All zeros or multiple tied answers:** a tie-breaking policy must be defined. The code keeps the earliest end; when both end and sum are tied, it prefers the earliest start.
- **Duplicate values:** if the first position of the `min`/`max` value is needed, update the position only when `x < min` or `x > max`, not on equality; `<` versus `≤` directly affects the contract.
- **Numeric overflow:** `int` can overflow when summing many elements. `long` prevents this for sums of `int` arrays of feasible Java size; if the data consists of `long` values or the problem lacks an appropriate sum bound, consider `BigInteger` or an explicit overflow policy.
- **Order:** computing sum/`min`/`max` does not mathematically depend on element order, whereas finding contiguous subarrays, counting streaks, and finding first indices **do depend** on order. You cannot shuffle the sequence and expect the same segment boundaries.
- **Input mutation:** both methods only read the array. If another thread concurrently modifies the sequence during the scan, the result's meaning is no longer based on a consistent snapshot; the contract should require that the input not be modified during execution.

## 10. When Is a Single Pass with O(1) State Insufficient?

Not every sequence computation has a single-pass, constant-space exact solution in all cases. The amount of state needed depends on **what past information the future might ask about again**.

Some examples:

1. **Finding distinct values in an unbounded domain:** storing only sum and `min`/`max` is insufficient; a set or hash map whose size grows with the number of distinct values is usually needed.
2. **Printing all prefix sums after reading the entire stream:** if they must be stored to answer random queries later, an array of prefix sums or external storage is needed. If they can be printed immediately as computed, a single pass with O(1) internal memory is still possible.
3. **Exact median of an arbitrary stream:** there is no simple running accumulation like a sum; order-maintaining structures generally must retain many values or extra information.
4. **Sliding window of length `k`:** as the element at the front of the window leaves the range, a deque, frequency counter, or structure storing info about `k` elements may be needed depending on the operation.
5. **Queries that modify data after scanning:** a single final accumulated state cannot support arbitrary updates and range queries; a different data structure is required.

Conversely, some problems that look harder on the surface still permit a small state if the right invariant is found: Kadane's maximum subarray sum only needs the best subarray ending at the previous position and one global best result.

## 11. Contract-Based and Invariant-Based Testing

For `summarize`:

| Input | Expected result |
| --- | --- |
| `[3, −2, 5, −7, 4, 4, −1]` | `sum=6`, `min=−7`, `max=5`, `evenCount=3`, `firstEvenIndex=1` |
| `[−3, −1]` | `sum=−4`, `min=−3`, `max=−1`, `evenCount=0`, `firstEvenIndex=−1` |
| `[2]` | `sum=2`, `min=2`, `max=2`, `evenCount=1`, `firstEvenIndex=0` |
| `[Integer.MAX_VALUE, Integer.MAX_VALUE]` | `sum=4294967294` (`long`) |
| `[]` | `IllegalArgumentException` |
| `null` | `NullPointerException` |

For `maxSubarray`:

| Input | Maximum sum | Segment `[from, toExclusive)` |
| --- | ---: | --- |
| `[3, −2, 5, −7, 4, 4, −1]` | 8 | `[4, 6)` |
| `[−6, −2, −5]` | −2 | `[1, 2)` |
| `[5]` | 5 | `[0, 1)` |
| `[0, 0]` | 0 | `[0, 1)` by tie-breaking rule |
| `[2, −1, 2]` | 3 | `[0, 3)` |
| `[]` | Exception | `IllegalArgumentException` |

Beyond sample cases, test **properties**:

- For every valid input, `summarize.sum` must equal the sum computed in `long`; `min ≤ every element ≤ max`; `evenCount` is in `[0, n]`; `firstEvenIndex = −1` if and only if there are no even numbers.
- For `maxSubarray`, `0 ≤ from < toExclusive ≤ n`; the sum of elements in the returned slice equals the `sum` field; no non-empty subarray has a larger sum.
- Neither method modifies the contents of the input array.

On **short** random arrays, an O(n²) or O(n³) brute-force check over all subarrays can serve as an oracle to compare the maximum sum and catch bugs in Kadane's algorithm. A slow oracle remains useful when test sizes are small. When checking segment boundaries as well, the **exact same tie-breaking rule** must be applied; otherwise, two results at different positions with the same optimal sum may both be valid under different contracts.

## 12. Common Implementation Mistakes

1. **Failing to define the state after each step.** Having variables without knowing whether they represent the prefix or a segment ending at `i` leads to incorrect updates. Write the invariant in one precise sentence before coding.
2. **Initializing `min`/`max` to `0`.** This returns wrong extrema on all-positive or all-negative sequences. Initialize from the first element or define the empty case separately.
3. **Unintentionally allowing empty subarrays.** Kadane with `bestSum = 0` returns the wrong answer for all-negative arrays when a non-empty subarray is required.
4. **Updating state in the wrong order.** Using the new `endingSum` in a formula that needs the old `endingSum` in other branches can double-count an element. Use temporary variables or update in a proven order.
5. **Losing indices when resetting a segment.** When starting a new segment at `i`, `endingStart = i` must be updated; when a new best is achieved, save both boundaries.
6. **Overflow due to choosing a narrow type.** Casting to `long` *after* an `int` addition has already overflowed cannot save the result. Use a `long` accumulator from the beginning.
7. **Confusing whole-sequence sum with contiguous segment sum.** The maximum sum of a contiguous subarray is not the sum of arbitrarily chosen positive elements.
8. **Assuming a single `for` loop means O(n).** If the loop body calls a function that recomputes a prefix sum of length `i`, total time is Θ(n²) even though only one outer `for` loop is written.
9. **Storing unnecessary data.** Keeping all prefix sums when only the final sum is needed unnecessarily increases memory to O(n).
10. **Failing to test empty arrays, `null`, all-negative arrays, single-element arrays, and tied sums.** These cases commonly expose initialization and tie-breaking bugs.

## 13. Checklist for Designing a Single-Pass Accumulation Algorithm

- [ ] Clearly defined output, input constraints, and policy for empty/`null` sequences.
- [ ] Every state variable has a definition directly tied to the prefix read so far.
- [ ] Initial state is correct and does not break edge cases.
- [ ] Updates use only the old state and the new element, without depending on discarded data that was not saved.
- [ ] An invariant is proven from initialization through every update to termination.
- [ ] Segment indices, first positions, and tie-breaking rules are clearly defined.
- [ ] Numeric types are wide enough, with overflow policy and `[l, r)` boundaries understood.
- [ ] Update cost is genuinely O(1) if claiming O(n) overall time.
- [ ] Space measurement accounts for auxiliary state, distinct from input array memory.
- [ ] Tested sample sequences, empty arrays, single-element arrays, all-negative/all-zero arrays, numeric extremes, and tied cases.
- [ ] If multiple results are needed, determined whether states can be combined in **the same single pass**.

**Key takeaway:** a single pass is effective because it builds a state holding just the part of the past needed for the future. The invariant tells you *why* the updates are correct; cost analysis tells you *why* the algorithm scales linearly; testing confirms that the implementation adheres to its contract.
