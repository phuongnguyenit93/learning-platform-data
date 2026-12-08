# Sorting First to Simplify Processing Steps

**Sort-first preprocessing** is an algorithm design technique in which we deliberately transform data from its initial order into an order determined by a key, accepting the sorting cost so that subsequent operations become simpler and provably efficient. Once data is sorted, equal elements become adjacent, every value to the left is no greater than the current value, intervals can be swept by endpoints, and threshold queries exhibit a monotonic boundary.

The key is not always "just sort and solve." We must ask: **Is the original order part of the problem? What invariant becomes available after sorting? Is the sorting cost paid off? Do we need to preserve original indices or stability among records with equal keys?**

This lesson belongs to the **Transformations and Preprocessing** group, focusing on using sorting as a transformation step to solve problems involving sequences, pairs of elements, intervals, and offline queries. The main examples use Java 17, with deterministic outputs and invariant explanations.

## 1. What Does Sorting Change?

Given the sequence:

~~~text
Original:              [7, 1, 3, 3, 2, 7, -1]
Sorted non-decreasing: [-1, 1, 2, 3, 3, 7, 7]
~~~

The sorted array still contains the exact values `-1, 1, 2, 3, 3, 7, 7`, each with the same **occurrence count**. However, the elements have changed positions. From the new order, several properties follow:

- Two elements with the same value are not separated by elements of another value: duplicates form a **contiguous group**.
- If `i < j`, `a[i] <= a[j]`; thus, batches of candidates can be eliminated when comparing a pair sum against a threshold.
- The condition `a[i] <= x` holds on a **prefix**, while `a[i] > x` holds on a **suffix**, enabling binary search.
- After sorting intervals by their left endpoints, the next interval cannot start before previously processed intervals, enabling a single-pass merge.
- After sorting events by time, state can be updated chronologically instead of checking every pair of events.

These conclusions depend on the **comparison key**. For `(score,id)` objects, sorting by `score` creates monotonicity in `score`, and does **not automatically** create monotonicity in `id`.

### What Is Preserved, and What Is Not?

**Preserved:** the multiset of values or records if sorting only permutes elements, element counts, and properties depending solely on the multiset such as min, max, sum, or existence of two values with a specific sum.

**Potentially altered:** original indices, chronological order, adjacency relationships in the original sequence, contiguous subarrays, and the relative order of two records with equal keys if the sort is unstable.

For example, if a problem asks for the **maximum contiguous subarray sum**, you cannot arbitrarily sort the sequence first, because after sorting, adjacent elements can be completely different. To use sort-first safely, you must prove that **the original order does not affect the objective**, or carry along enough original metadata to recover the result.

## 2. Preprocessing Cost and Break-Even Point

Let `n` be the number of elements and `q` be the number of queries. With a general comparison sort, the cost is typically `O(n log n)`, whereas post-sort processing can be just `O(n)` or `O(log n)` per query.

| Strategy | Preparation cost | Per-request cost | Total cost |
| --- | --- | --- | --- |
| Scan original array for each threshold `x` | `O(1)` | `O(n)` | `O(nq)` |
| Sort once, then binary search by `x` | `O(n log n)` | `O(log(n+1))` | `O(n log n + q log(n+1))` |
| Sort once, then merge/traverse entirely | `O(n log n)` | `O(n)` for one pass | `O(n log n)` |
| Find min or max once | No sort needed | `O(n)` scan | `O(n)` |

Therefore:
- **A single query:** an `O(n)` scan suffices; sorting in `O(n log n)` is not worthwhile.
- **Many queries on immutable data:** sorting once and answering each query in `O(log n)` pays off.
- **Sorted output required:** the sort cost itself is part of the requirement.
- **Data mutates between queries:** re-sorting every time can be expensive; consider an online data structure.

When stating "after sorting, solved in `O(n)`," you must explicitly note that **the total algorithm is `O(n log n + n) = O(n log n)`**, without omitting the upfront cost. If the data is guaranteed to be pre-sorted, there is no need to sort again, leaving only the processing cost.

In practice, cost also depends on memory, cache, long string comparisons, boxing, object allocation, GC, and record representation. Big-O notation provides a basis for comparing scalability, not a guarantee of measured wall-clock time on every machine.

## 3. Pattern 1: Grouping, Frequency Counting, and Deduplication

After sorting `[7,1,3,3,2,7,-1]`, we obtain:

~~~text
Sorted sequence:  [-1, 1, 2, 3, 3, 7, 7]
Value groups:     [-1] [1] [2] [3,3] [7,7]
Distinct values:  [-1, 1, 2, 3, 7]
Frequencies:      -1:1, 1:1, 2:1, 3:2, 7:2
~~~

**Deduplication algorithm:** after sorting, iterate `i` from `0` to `n−1`; write `a[i]` to the result if `i=0` or `a[i]` differs from the immediately preceding value. You can use two pointers `read` and `write` on a copy of the sorted array to compact in place at the front and slice out the exact elements needed.

**Frequency counting algorithm:** track the group start position `start`, advance `end` to the first position with a different value; the group's frequency is `end-start`. Every element is visited exactly once during the scan.

### Why Is This Correct?

Suppose `a[i] = a[j] = v` with `i < j` in a non-decreasing sorted array. Every element in between satisfies `v <= a[k] <= v`, so it must also equal `v`. Hence all elements of the same value lie in **one contiguous segment**. Taking the start of each segment yields **exactly one occurrence of each value**.

**Complexity:** sort `O(n log n)`, scan `O(n)`, total `O(n log n)`. If a new list of values is needed, output space can be `O(n)`. If only frequency counting is needed, a `HashMap` typically achieves `O(n)` expected time and `O(u)` space for `u` distinct values, though it **does not automatically produce ascending key order**.

**Common pitfalls:** accessing `a[0]` on an empty array; removing duplicates when the problem requires preserving multiplicities; confusing "extract distinct values" with "extract records with distinct identities." If multiple records share the same key but carry different data, confirm the exact grouping requirement.

## 4. Pattern 2: Two Pointers After Sorting for Target Pair Sum

Given an array of `n` numbers, find **a pair of elements at two distinct indices** whose sum equals `target`, or report none exists. This problem does not require the first pair by original index and does not require listing all pairs.

After sorting in ascending order, set `left=0` and `right=n−1`:

~~~text
while left < right:
    sum = a[left] + a[right]
    if sum == target: pair found
    if sum < target: left = left + 1
    else: right = right - 1
If pointers meet: no pair exists
~~~

### Why Is It Safe to Discard One End?

If the current sum is **less than `target`**, because `a[right]` is the largest element in the candidate range, we have:

~~~text
for all j <= right:
    a[left] + a[j] <= a[left] + a[right] < target
~~~

Thus `a[left]` cannot pair with any remaining position to reach `target`. Incrementing `left` is a **safe elimination**.

If the current sum is **greater than `target`**, because `a[left]` is the smallest element in the range, for all `i >= left`, `a[i]+a[right] >= a[left]+a[right] > target`. Thus decrementing `right` is also safe.

Each step moves one pointer inward, so the post-sort pass takes only `O(n)`. The algorithm is correct because **non-decreasing order turns eliminating one pointer into eliminating an entire set of impossible candidates**.

### Example Involving Both Left and Right Shifts

~~~text
Input:          [8, 3, 5, 2, 7, 3]
After sorting:  [2, 3, 3, 5, 7, 8]
target = 12
~~~

| Values at left / right | Sum | Action |
| --- | ---: | --- |
| 2 / 8 | 10 | Too small → increment left |
| 3 / 8 | 11 | Too small → increment left |
| 3 / 8 | 11 | Too small → increment left |
| 5 / 8 | 13 | Too large → decrement right |
| 5 / 7 | 12 | Pair found |

The result can be **(5,7)**; in the original array, they are at **indices 2 and 4** (0-based).

If the problem requires **returning original indices**, you must not simply sort an `int[]` and return positions in the sorted array. Store `(value,originalIndex)` records, sort by `value`, and carry `originalIndex` along. With `target=6`, the two `3`s at original indices **1 and 5** form a valid pair; the condition `left<right` guarantees the two indices are genuinely distinct.

**Watch out for overflow:** adding two `int`s as `int` can overflow. In Java, cast one operand to `long` before adding: `long sum=(long) a[left]+a[right]`. Comparators for records must also use `Integer.compare` or `Comparator.comparingInt`, never subtraction of two integer keys.

**Trade-off:** a one-off two-sum can use `HashMap` in `O(n)` expected time with `O(n)` space, without sorting. Sort + two pointers in `O(n log n)` is suitable when the data is already sorted, other operations are needed on that order, or you want to solve a family of multiple thresholds/pairs. Do not sort merely for the sake of using two pointers.

## 5. Pattern 3: Merging Intervals After Sorting by Left Endpoint

Given `m` **closed** intervals `[start,end]` with `start <= end`. The goal is to output intervals representing the **union of the original intervals**, with overlapping or endpoint-touching intervals merged and sorted by `start`.

Example:

~~~text
Input:
[5,7], [1,3], [2,4], [8,8], [7,9], [12,15]

After sorting by start:
[1,3], [2,4], [5,7], [7,9], [8,8], [12,15]

Result:
[1,4], [5,9], [12,15]
~~~

### Algorithm

1. Sort intervals by `start` ascending; on ties in `start`, optionally break ties by `end` for clarity.
2. Maintain a result list, initially empty.
3. For each new interval `next=[l,r]`:
   - If the result is empty: append a copy of `next`.
   - If the last interval is `current=[L,R]` and `l <= R`: replace the last interval with `[L,max(R,r)]`.
   - If `l > R`: append a separate interval.
4. Return the result after processing all intervals.

**Why is `max(R,r)` needed?** If `current=[1,10]` and `next=[3,4]`, the second interval **lies completely inside** the first. Setting `current.end=4` would lose `[4,10]`; using `max` preserves the true union.

### Sweep Invariant

After processing `t` intervals in `start` order, the result list represents the exact union of those `t` intervals, with no two intervals in the list overlapping under the merge rule.

For the next interval `[l,r]`, if `l<=R`, the overlap/touch allows merging without changing the covered set of points. If `l>R`, the current interval is disjoint from the last one; since subsequent intervals have `start` **no smaller than `l`**, they can never reach back to bridge onto already finalized intervals. Thus, appending a new interval is safe.

**Cost:** sort `O(m log m)`, scan `O(m)`, total `O(m log m)`. If the input is already sorted by `start`, only the `O(m)` merge pass is needed.

### Closed vs. Half-Open Intervals

Two closed intervals `[1,3]` and `[3,5]` **intersect at point 3** and merge into `[1,5]`. Two half-open intervals `[1,3)` and `[3,5)` **do not intersect**, yet their union equals `[1,5)`, so they can be merged if the problem requires a **minimal representation of the union**, not only merging on strict intersection. Define the merge condition upfront according to the specification.

For closed intervals over integers, `[1,2]` and `[3,4]` **do not intersect**, even though no integer lies between them. If a problem allows merging **adjacent** integer intervals, that condition differs from merging only intersecting intervals. Never automatically write `end+1` on `int` without checking overflow.

## 6. Pattern 4: Multiple Threshold Queries and Binary Search

Suppose `n` integers **do not change between queries**, along with `q` questions:

> How many elements are `<= x`?

Scanning separately per question takes `O(nq)`. After sorting the array in non-decreasing order, elements `<= x` form **a contiguous prefix**. The length of this prefix is the index of the first element **> x**, i.e., the **upper bound**.

Example:

~~~text
Sorted array: [-1, 1, 2, 3, 3, 7, 7]
countAtMost(-2) = 0
countAtMost(3)  = 5
countAtMost(5)  = 5
countAtMost(7)  = 7
~~~

### Finding Upper Bound with Half-Open Bounds

~~~text
left = 0; right = n
while left < right:
    mid = left + (right-left) / 2
    if a[mid] <= x:
        left = mid + 1
    else:
        right = mid
return left
~~~

**Invariant:** every element before `left` is `<= x`; every element from `right` onward is `> x`. Because the data is sorted, a single comparison at `mid` suffices to classify half of the remaining positions. When `left=right`, that is the first boundary where the value is `> x`, so the count of elements `<= x` equals `left`.

Valid boundary results: returns `0` if all numbers are `> x`, and returns `n` if all numbers are `<= x`. Do not access `a[n]` after the function returns `n`, because that is a **logical insertion position**, not a valid element index.

**Distinguishing lower/upper bound:**
- `lower_bound(x)`: first position with value **>= x**, counting elements **< x**.
- `upper_bound(x)`: first position with value **> x**, counting elements **<= x**.
- Count of elements **equal to `x`** = `upper_bound(x) − lower_bound(x)`.

The `<` and `<=` conditions differ when duplicates exist, so `[2,2,2]` is a minimal counterexample to test.

**Total cost:** sort `O(n log n)` once; each query `O(log(n+1))`; `q` queries take `O(n log n + q log(n+1))`. If `q` is very small, scanning in `O(n)` per query may suffice and be simpler.

### Offline Variant: Sorting Queries Too

If there are many threshold queries, you can sort the queries by `x` ascending and sweep alongside the sorted values. For each `query.x`, advance a pointer `pos` past values `<= x`, then record the answer `pos`. **You must store `originalQueryIndex`** if results must be returned in the original query order. Complexity is roughly `O(n log n + q log q + n + q)`, avoiding `q` separate binary searches.

Common theme: sort-first turns elements satisfying a threshold into **a prefix**, allowing queries to be answered by a boundary instead of scanning everything each time.

## 7. Pattern 5: Sorting Events Chronologically and Sweeping

Problems often involve many events, such as job starts/ends, room entries/exits, session opens/closes, or coverage changes. Sorting by **timestamp** ascending lets us maintain an active state rather than checking all event pairs.

For **half-open intervals `[start,end)`**, generate events:
- `(start,+1)`: increase active count.
- `(end,-1)`: decrease active count.

Sort events by timestamp. At each timestamp `t`, you can **aggregate all deltas sharing the same timestamp** before updating the active count. That value remains constant over `[t,nextTimestamp)`. Grouping identical timestamps avoids transient discrepancies caused by processing starts before ends or vice versa at the same instant.

If a problem uses **closed** intervals or cares about the state "active right at `t`" under a specific event rule, the tie-breaking order differs. State the convention clearly before writing the comparator. No single start/end priority rule is right for every problem.

Event sorting is an instance of the **sweep line** method: sort along one coordinate, then use a sweeping state to solve the problem over the set of objects. When input data is already chronological, the sort step can be skipped, provided that order is **guaranteed**.

## 8. Complete Java 17 Example

The following program brings together four core applications:
1. Sort then deduplicate using `read`/`write` two pointers.
2. Sort then use upper bound to count elements `<=` a threshold.
3. Sort `(value,originalIndex)` records then find a target pair sum using two pointers.
4. Sort closed intervals then merge them, preserving original arrays via cloning.

The methods are independent, with explicit preconditions, and their outputs are verified below.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class SortBeforeProcessingDemo {
    record Entry(int value, int originalIndex) {}
    record Pair(int leftValue, int rightValue,
                int leftIndex, int rightIndex) {}

    static int[] distinctSorted(int[] input) {
        int[] sorted = input.clone();
        Arrays.sort(sorted);
        if (sorted.length == 0) {
            return new int[0];
        }
        int write = 1;
        for (int read = 1; read < sorted.length; read++) {
            if (sorted[read] != sorted[write - 1]) {
                sorted[write] = sorted[read];
                write++;
            }
        }
        return Arrays.copyOf(sorted, write);
    }

    // Returns one valid pair, without promising a unique pair.
    static Pair twoSumAfterSort(int[] input, long target) {
        Entry[] entries = new Entry[input.length];
        for (int i = 0; i < input.length; i++) {
            entries[i] = new Entry(input[i], i);
        }
        Arrays.sort(entries,
                Comparator.comparingInt(Entry::value)
                        .thenComparingInt(Entry::originalIndex));

        int left = 0;
        int right = entries.length - 1;
        while (left < right) {
            long sum = (long) entries[left].value()
                    + entries[right].value();
            if (sum == target) {
                return new Pair(entries[left].value(),
                        entries[right].value(),
                        entries[left].originalIndex(),
                        entries[right].originalIndex());
            }
            if (sum < target) {
                left++;
            } else {
                right--;
            }
        }
        return null;
    }

    static String pairText(Pair p) {
        if (p == null) {
            return "none";
        }
        return "values=(" + p.leftValue() + ", " + p.rightValue()
                + "), originalIndices=(" + p.leftIndex()
                + ", " + p.rightIndex() + ")";
    }

    // Closed intervals [start, end], with start <= end.
    static int[][] mergeClosedIntervals(int[][] input) {
        int[][] intervals = new int[input.length][2];
        for (int i = 0; i < input.length; i++) {
            if (input[i] == null || input[i].length != 2
                    || input[i][0] > input[i][1]) {
                throw new IllegalArgumentException("Invalid interval");
            }
            intervals[i] = input[i].clone();
        }
        Arrays.sort(intervals, (a, b) -> {
            int byStart = Integer.compare(a[0], b[0]);
            return byStart != 0
                    ? byStart : Integer.compare(a[1], b[1]);
        });

        List<int[]> merged = new ArrayList<>();
        for (int[] next : intervals) {
            if (merged.isEmpty()
                    || next[0] > merged.get(merged.size() - 1)[1]) {
                merged.add(next.clone());
            } else {
                int[] current = merged.get(merged.size() - 1);
                current[1] = Math.max(current[1], next[1]);
            }
        }
        return merged.toArray(new int[0][]);
    }

    // Array sorted must already be in non-decreasing order.
    static int countAtMost(int[] sorted, int x) {
        int left = 0;
        int right = sorted.length;
        while (left < right) {
            int mid = left + (right - left) / 2;
            if (sorted[mid] <= x) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }
        return left;
    }

    public static void main(String[] args) {
        int[] values = {7, 1, 3, 3, 2, 7, -1};
        int[] sorted = values.clone();
        Arrays.sort(sorted);

        System.out.println("sorted=" + Arrays.toString(sorted));
        System.out.println("distinct="
                + Arrays.toString(distinctSorted(values)));
        for (int x : new int[]{-2, 3, 5, 7}) {
            System.out.println("count<=" + x + "="
                    + countAtMost(sorted, x));
        }
        System.out.println("originalPreserved="
                + Arrays.equals(values,
                    new int[]{7, 1, 3, 3, 2, 7, -1}));

        int[] pairInput = {8, 3, 5, 2, 7, 3};
        System.out.println("twoSum12="
                + pairText(twoSumAfterSort(pairInput, 12)));
        System.out.println("twoSum6="
                + pairText(twoSumAfterSort(pairInput, 6)));
        System.out.println("twoSum100="
                + pairText(twoSumAfterSort(pairInput, 100)));

        int[][] sourceIntervals = {
            {5, 7}, {1, 3}, {2, 4},
            {8, 8}, {7, 9}, {12, 15}
        };
        int[][] merged = mergeClosedIntervals(sourceIntervals);
        System.out.println("merged=" + Arrays.deepToString(merged));

        int[][] empty = {};
        System.out.println("emptyIntervals="
                + Arrays.deepToString(mergeClosedIntervals(empty)));
    }
}
~~~

Save the file as **SortBeforeProcessingDemo.java**. With **JDK 17 or higher**, run:

~~~bash
javac SortBeforeProcessingDemo.java
java SortBeforeProcessingDemo
~~~

**Exact output:**

~~~text
sorted=[-1, 1, 2, 3, 3, 7, 7]
distinct=[-1, 1, 2, 3, 7]
count<=-2=0
count<=3=5
count<=5=5
count<=7=7
originalPreserved=true
twoSum12=values=(5, 7), originalIndices=(2, 4)
twoSum6=values=(3, 3), originalIndices=(1, 5)
twoSum100=none
merged=[[1, 4], [5, 9], [12, 15]]
emptyIntervals=[]
~~~

### Implementation Decisions to Note

**Original data is preserved:** `distinctSorted` and the count-array sort use `.clone()`, `twoSumAfterSort` creates new `Entry` instances, and `mergeClosedIntervals` clones each two-element interval. The program does not force callers to lose original order or values.

**`Pair` and `Entry` are records:** Java 17 supports this syntax. Each `Entry` holds `value` and `originalIndex`; sorting by value then index provides deterministic tie-breaking. `Pair` returns one solution; there is no guarantee of uniqueness or being first by original index order.

**Sum of two `int`s promoted to `long` before addition:** `(long) entries[left].value() + entries[right].value()` prevents `int` overflow. The method accepts a `long` target, so sums outside the `int` range are handled properly.

**Intersecting intervals:** the code uses `next[0] <= current[1]` to merge overlapping or touching closed intervals; an interval nested inside another does not shrink the right endpoint because `Math.max` is used.

**`countAtMost` does not re-sort:** the method is called on `sorted` and relies on the precondition that the input is already non-decreasing. One sorted copy can serve many queries without repeating the sort cost.

**Memory:** copies and `Entry` objects are deliberate choices to preserve inputs and metadata. Do not claim "the entire algorithm uses `O(1)` auxiliary space" just because the post-sort scan uses a couple of pointers.

## 9. Proving Correctness of Sort-First

A solid proof requires two parts: **why sorting is valid for the objective** and **why post-sort processing is correct**.

### 9.1. Valid Preprocessing

If the problem only depends on the **multiset of values**, sorting merely permutes elements and does not alter the solution. Examples: whether two numbers sum to `x`, how many elements are `<= x`, or which distinct values appear. Sorting does not break such properties.

If the problem asks for values together with **original indices**, you can retain `(value, originalIndex)` records and map the answer back to original indices. However, if the problem asks about **contiguous subarrays**, sorting alters the set of valid subarrays and cannot be used without an equivalence proof.

### 9.2. Two-Pointers Invariant

Within the candidate segment `[left,right]`, if an unfound solution pair still exists, at least one solution lies entirely within that segment. When the sum is too small, discard `left` because it cannot pair with any remaining value to reach `target`. When the sum is too large, discard `right` because pairing it with any remaining value is still too large. Each step narrows the segment, so the algorithm terminates and never misses an existing solution.

### 9.3. Interval Merging Invariant

After scanning a prefix of intervals sorted by `start`, the result list holds the exact union of seen intervals and consists of non-overlapping intervals. When the next interval starts at or before the last interval's `end`, merging preserves the union; when it starts later, the new interval is disjoint from the last one. Because remaining `start` values cannot decrease, completed intervals never need to be revisited.

### 9.4. Upper Bound Invariant

In binary search, all positions before `left` are known to hold values `<= x`, while all positions from `right` to the end are known to hold values `> x`. Because `a` is sorted, testing a single `mid` classifies the corresponding half. When `left=right`, that index is the exact count of positions `<= x`. Correctness of upper bound **depends on prior correct sorting**.

From these invariants, sorting does more than "make code cleaner": it **creates a provable structure**, allowing safe candidate elimination or finalizing segments of the result.

## 10. Complexity Analysis and Practical Memory Usage

| Task | Preprocessing | Post-sort processing | Total time | Extra memory in example code |
| --- | --- | --- | --- | --- |
| Distinct values (`n` numbers) | `O(n log n)` | `O(n)` | `O(n log n)` | `O(n)` due to clone and result |
| Two-sum with original indices | `O(n log n)` | `O(n)` | `O(n log n)` | `O(n)` `Entry` objects and reference array |
| Merge `m` intervals | `O(m log m)` | `O(m)` | `O(m log m)` | `O(m)` copies and result |
| `q` queries for `count<=x` | `O(n log n)` | `O(log(n+1))` per query | `O(n log n + q log(n+1))` | `O(n)` single clone |
| `e` time events | `O(e log e)` | `O(e)` | `O(e log e)` | Depends on event storage |

**Library overhead:** `Arrays.sort(int[])` mutates the primitive array in place; `Arrays.sort(Object[],Comparator)` may allocate buffer space and carries reference-sorting overhead. Actual RAM usage depends on JDK version/runtime and implementation. Claiming `O(1)` space for the entire example program is false because inputs are cloned and records are allocated.

**Already-sorted input:** if the input is guaranteed to be non-decreasing, preprocessing can be skipped. However, if data merely **looks** sorted in a few samples, do not blindly omit sorting. You can verify sortedness in an `O(n)` scan when appropriate for the contract.

**Large output:** if a problem requires listing all pairs satisfying a condition, there can be `Θ(n²)` results. No method can output every pair faster than the number of pairs produced, regardless of sorting.

## 11. Stability, Secondary Keys, and Safe Comparisons

A **stable sort** preserves the original relative order of records that a comparator evaluates as equal. For example:

~~~text
Before:  [(2,A), (1,B), (2,C)]
Stable:  [(1,B), (2,A), (2,C)]
~~~

In Java 17, `Arrays.sort(T[],Comparator)` is guaranteed stable by contract. However, a primitive `int[]` has no separate identity for equal numbers to observe stability. If auxiliary fields are attached, sort **full records** or **indices** instead of sorting only the key column.

A comparator ordered by `value` then `originalIndex` restores index order within equal-value groups. Yet this is a **two-level comparison key**, and does not by itself prove the underlying sort algorithm is stable.

### Avoiding Overflow in Comparisons

A comparator like `(a,b) -> a.value-b.value` can overflow `int` on extreme keys, flipping signs and breaking transitivity. Use `Integer.compare(a.value,b.value)`, `Comparator.comparingInt`, or `Long.compare` when using `long`.

In Java, `Integer.MAX_VALUE - Integer.MIN_VALUE` overflows `int`. Similarly, adding two `int`s can overflow before comparing to `target`. Remember to **widen types before arithmetic**, not after assigning the result to a `long`.

Comparators must define a consistent total order without relying on mutable global state during sorting. With two keys, define clear tie-breaking rules and do not accidentally reverse the secondary key's direction.

### Which Key Fits Best?

- Grouping/frequency: sort by the key you want to group on.
- Merging intervals: sort by `start`, optionally break ties by `end`.
- Two-sum: sort by **numeric value**, not `originalIndex`.
- Deadline scheduling: sort by **finish time** or deadline only if a greedy proof requires it, not arbitrarily.
- Sweep line: sort by **time coordinate**; at equal times, handle tie-breaking according to interval type.

Choosing the wrong comparison key produces a "sorted" array that **lacks the invariant required by the processing step**.

## 12. When Should You Not Sort First?

**Problems dependent on original order.** For instance, finding the maximum contiguous subarray sum of `[5,-100,5]`. The true answer on the original sequence is `5`. If sorted to `[-100,5,5]`, the contiguous subarray `[5,5]` has sum `10`, which **does not exist in the original data**. This is a direct counterexample showing sorting can alter the problem.

**Problems needing only a single linear statistic.** Finding min, max, sum, checking existence, or a one-off conditional count usually takes `O(n)` with a scan; `O(n log n)` sorting is unnecessary.

**Online problems with frequent updates.** After every insert/delete, answering order queries immediately by re-sorting everything can cost repeated `O(n log n)`. Depending on requirements, use a heap, balanced tree, Fenwick tree, segment tree, or an updatable index.

**Problems suited to hashing.** One-off two-sum, frequency counting, or exact-key existence checks often have `O(n)` expected hash-based solutions. Use hashing if order is not needed; use sorting if later steps need order or to avoid hash overhead.

**Small key domains.** For integers in a small range, a counting array or bucket sort can be cheaper than comparison sorting. Account for key bounds and memory, and do not blindly apply it to records with complex comparators.

**Data larger than RAM.** When data does not fit in RAM, external sorting and merging disk runs can be more appropriate than in-memory algorithms. I/O cost, buffer sizing, and read/write passes matter as much as Big-O in `n`.

## 13. Edge Cases and Self-Testing

| Case | Sample input | Expected result |
| --- | --- | --- |
| Empty input | `[]` | `Distinct=[]`, `count<=x=0`, no two-sum |
| Single element | `[5]` | `Distinct=[5]`, cannot pair an index with itself |
| All equal values | `[2,2,2]` | `Distinct=[2]`, `count<=2=3` |
| Negative numbers | `[-1,2,-1,3]` | `Distinct=[-1,2,3]` |
| Two-sum with equal values | `[3,3], target=6` | Pair at two distinct indices |
| No two-sum | `[1,2,3], target=10` | No pair |
| Nested intervals | `[[1,10],[3,4]]` | `[[1,10]]` |
| Touching closed intervals | `[[1,2],[2,3]]` | `[[1,3]]` |
| No intervals | `[]` | Empty interval list |
| Query below min | `[-5,0,10], x=-6` | `count<=x = 0` |
| Query above max | `[-5,0,10], x=11` | `count<=x = 3` |
| Extreme values | `[Integer.MIN_VALUE,Integer.MAX_VALUE]` | Comparator and addition must not overflow |

To test against an **oracle**:
1. On small arrays, deduplicate with a `Set` and sort the set elements to compare lists.
2. Two-sum: iterate over all index pairs `i<j` and sum as `long`. If the solution returns a pair, validate both indices, their sum, and that the indices differ; **do not require** matching the exact pair found first by the oracle.
3. Merge intervals: verify the output is non-overlapping, sorted, and preserves the union of intervals; compare against a slower implementation on small inputs.
4. `Count<=x`: count via a linear scan of the original array and compare against upper bound on the sorted array.
5. Test already-sorted, reversed, duplicate-heavy, empty, negative, extreme inputs, and multiple queries with identical thresholds.

Tests uncover implementation bugs; **invariants** prove correctness over all inputs satisfying preconditions.

## 14. Common Mistakes

1. **Omitting the sort cost** when reporting overall complexity.
2. **Losing original indices while sorting** and returning positions in the sorted array as if they were original positions.
3. **Removing duplicates** when the problem needs multiplicities or distinct records.
4. **Using two pointers on unsorted data** without monotonicity to justify moving pointers.
5. **Confusing upper bound with lower bound**, mixing up `<` and `<=` on duplicate keys.
6. **Forgetting closed vs. half-open interval conventions** when merging touching intervals.
7. **Assigning `end` instead of `max(end)`** on nested intervals.
8. **Writing comparators with `int` subtraction**, causing overflow on extreme values.
9. **Re-sorting on every query** even when data is static and a sorted copy can be reused.
10. **Confusing stable sort with secondary keys**: stability preserves original order among elements the comparator deems equal; secondary keys change the comparison relation.
11. **Assuming sortedness justifies any greedy step**: greedy choices require their own separate proof.
12. **Reporting complexity smaller than the output size** when the problem requires printing a huge number of pairs or intervals.

## 15. Self-Practice and Answers

**Exercise 1.** Sort `[4,1,4,2,1,3]` then extract distinct values and frequencies.

*Answer:* Sorted `[1,1,2,3,4,4]`; distinct `[1,2,3,4]`; frequencies `1:2, 2:1, 3:1, 4:2`.

**Exercise 2.** Given sorted `[1,2,4,5,7,11]` and `target=9`, trace two pointers until a pair is found.

*Answer:* `1+11=12` is too large so move `right` down to `7`; `1+7=8` is too small so move `left` up to `2`; `2+7=9`, pair `(2,7)` found.

**Exercise 3.** Array `[8,3,5,2,7,3]` and `target=12`, requiring two original indices. What must be preserved when sorting?

*Answer:* Must keep `(value,originalIndex)` or an equivalent mapping, because sorted positions are not original positions. One valid pair is values `(5,7)` at indices `(2,4)`.

**Exercise 4.** What do closed intervals `[[1,4],[2,3],[6,8],[8,11]]` merge into?

*Answer:* `[[1,4],[6,11]]`. `[2,3]` lies inside `[1,4]` so it does not shrink the interval; `[6,8]` and `[8,11]` touch at `8`.

**Exercise 5.** Given 100,000 numbers and 100,000 `countAtMost(x)` queries, compare re-scanning per query vs. sort + binary search.

*Answer:* Scanning has an `O(nq)` bound, roughly 10 billion checks in the worst case; sorting once + binary search per query has an `O(n log n + q log n)` bound, far better for static data.

**Exercise 6.** Why can't `[5,-100,5]` be sorted before finding the maximum contiguous subarray sum?

*Answer:* After sorting `[-100,5,5]`, the subarray `[5,5]` has sum `10`, which does not exist contiguously in the original array; the true answer is `5`.

**Exercise 7.** Do half-open intervals `[1,3)` and `[3,5)` intersect? Can they be merged into `[1,5)`?

*Answer:* They do not intersect because `3` is not in `[1,3)`; however, their union equals `[1,5)`, so they can be merged when a minimal union representation is desired. Distinguish "intersecting" from "union-mergeable."

**Exercise 8.** You only need the minimum of one million elements. Should you sort first?

*Answer:* No. A single `O(n)` scan with `O(1)` auxiliary space is better than sorting everything in `O(n log n)` just to take the first element.

## Conclusion

**Sort-first** is a useful preprocessing step when the new order creates a **monotonic invariant**:

- Equal values become adjacent → grouping, frequency counting, deduplication.
- Two ends on an ascending array → finding pairs via two pointers.
- Intervals sorted by `start` → merging in a single sweep.
- Ascending data → threshold queries via lower/upper bound.
- Events sorted chronologically → sweep line with clear tie-breaking rules.

What matters most is **proving sorting does not alter the problem**, **choosing the right key**, **retaining needed metadata**, **counting the sort cost**, and **using alternative algorithms when original order or online updates prohibit sorting**.
