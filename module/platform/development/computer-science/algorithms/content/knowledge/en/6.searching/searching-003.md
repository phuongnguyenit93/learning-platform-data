# Binary Search with Interval Invariants

Binary search is a technique for repeatedly narrowing a candidate range using **known ordering**. When data is sorted, a single comparison at the middle position can eliminate an entire half of the range under consideration. However, the hard part is not the loop syntax, but proving that **every elimination is safe**: the desired answer remains inside the surviving interval.

This lesson uses a consistent interval model, the **half-open [lo, hi)**: inclusive of lo and exclusive of hi. We build a clear invariant, trace each loop iteration, prove correctness and termination, handle empty arrays, duplicates, and missing elements, and implement everything in Java 17+.

## 1. Conditions for using binary search

Suppose we have an integer array a of length n, sorted in **nondecreasing** order: a[0] ≤ a[1] ≤ ... ≤ a[n−1]. Equal values are allowed. For example:

~~~text
Index:  0  1  2  3  4  5
Value:  1  2  2  2  5  9
~~~

We want to search for target = 2. Every value smaller than 2 precedes values equal to or greater than 2. Hence an entire segment can be discarded based on a comparison with the middle value.

**Mandatory precondition:** the array is sorted nondecreasingly under the exact comparison used. The Java methods in this lesson check for non-null input, but **do not rescan to verify sortedness**. Checking order every time with an O(n) scan would prevent the call from remaining O(log n). When the array is unsorted, binary search results are not guaranteed; sort first if the application contract permits changing order, or use another search method.

Each binary search variant must answer its exact question: find **one** position with value target, find the **first position**, find the **insertion position**, or count occurrences? Defining the output before writing comparison conditions is decisive.

## 2. Finding lower bound: the most general form with duplicates

Define **lowerBound(a, target)** as the smallest index i in the range **0 to n** such that:

- If i < n then a[i] ≥ target.
- Every index j < i satisfies a[j] < target.
- If all elements are smaller than target, return n, meaning the insertion position at the end.

There does not need to be any element equal to target. For example, with [1, 2, 2, 2, 5, 9]:

| target | lowerBound | Meaning |
| ---: | ---: | --- |
| 0 | 0 | Insert before 1 |
| 2 | 1 | First value not less than 2 |
| 3 | 4 | Insert before 5, even though 3 is absent |
| 9 | 5 | Value 9 at index 5 |
| 10 | 6 | Insert at the end of the array |

If the array is empty, n = 0 and `lowerBound` always returns 0. The return value is a **boundary position** in [0, n], not always a directly accessible index: index n is out of bounds.

## 3. Half-open interval invariant [lo, hi)

This is the core of the algorithm. Initialize **lo = 0**, **hi = n**, meaning the unclassified interval is [lo, hi).

At the **start of every iteration**, we simultaneously maintain three conditions:

1. **0 ≤ lo ≤ hi ≤ n**.
2. Every index i < lo is already known to have **a[i] < target**.
3. Every index i ≥ hi is already known to have **a[i] ≥ target**.

Thus the `lowerBound` answer always lies in the boundary segment **[lo, hi]**; only elements in [lo, hi) remain unclassified. When the unclassified interval becomes empty, **lo = hi**, and that boundary itself is the answer.

The initial state is valid because:

- There are no indices before lo = 0.
- There are no indices from hi = n to n−1.
- All elements of the initial array lie in [0, n).

All claims about discarded portions hold vacuously at the start, even for an empty array.

## 4. How to update the two boundaries

While **lo < hi**, choose:

~~~text
mid = lo + (hi - lo) / 2
~~~

Here integer division truncates downward. Since lo < hi, we have **lo ≤ mid < hi**; therefore accessing a[mid] is safe.

If **a[mid] < target**, by sortedness all elements from lo through mid are smaller than target. None of them can be the `lowerBound` position. Thus:

~~~text
lo = mid + 1
~~~

If **a[mid] ≥ target**, all elements from mid rightward are at least target. The boundary position could be mid or to the left of mid. Thus:

~~~text
hi = mid
~~~

**Why not use hi = mid - 1?** In this half-open formulation, mid itself can still be the lower-bound answer; excluding it would fail when target first appears at mid. Using hi = mid pairs with the loop **`while (lo < hi)`**, so it cannot loop forever: mid is always strictly less than hi inside the loop, so the width hi−lo decreases.

**Why write mid = lo + (hi−lo)/2?** Directly computing (lo+hi)/2 can cause integer overflow in some languages or with large bounds. The difference form is safe for nonnegative array index bounds in Java.

## 5. Tracing concrete data and preserving the invariant

With a = [1, 2, 2, 2, 5, 9], target = 2:

| Step | lo before | hi before | mid | a[mid] | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 6 | 3 | 2 | a[3] ≥ 2 so hi = 3 |
| 2 | 0 | 3 | 1 | 2 | a[1] ≥ 2 so hi = 1 |
| 3 | 0 | 1 | 0 | 1 | a[0] < 2 so lo = 1 |
| End | 1 | 1 | — | — | lowerBound = 1 |

If we only sought *an* element equal to 2 and stopped immediately at mid = 3, the result 3 is a valid index but **not the first occurrence**. The lower bound algorithm keeps narrowing leftward to guarantee the result 1.

With target = 3, the steps are:

~~~text
[lo, hi) = [0, 6), mid = 3, a[3] = 2 < 3  -> lo = 4
[lo, hi) = [4, 6), mid = 5, a[5] = 9 >= 3 -> hi = 5
[lo, hi) = [4, 5), mid = 4, a[4] = 5 >= 3 -> hi = 4
Stops at lo = hi = 4: insertion position for 3; 3 is not in the array.
~~~

The key is that the invariant specifies what we **have proven about the discarded portions**, rather than just tracking two numbers lo and hi.

## 6. Proving correctness and termination

**Initialization:** the conditions in Section 3 hold for [lo, hi) = [0, n).

**Maintenance:** assume the conditions hold at the start of an iteration.

- If a[mid] < target, since the array is nondecreasing, every index ≤ mid has value < target. Assigning lo = mid + 1 expands the segment confirmed less than target without violating the condition on the right part.
- If a[mid] ≥ target, since the array is nondecreasing, every index ≥ mid has value ≥ target. Assigning hi = mid expands the segment confirmed not less than target without violating the condition on the left part.

In both cases, **0 ≤ lo ≤ hi ≤ n** still holds. Hence the invariant is preserved.

**Termination:** the width **hi − lo** is a nonnegative integer. Each iteration strictly decreases the width because either lo increases to at least mid + 1, or hi decreases to mid < old hi. A nonnegative integer cannot decrease forever, so the loop terminates.

**At termination**, lo = hi. Every index smaller than lo has value < target; every index from lo onward has value ≥ target. Therefore lo is the smallest index satisfying the lower-bound condition, or n if no element satisfies it.

This argument does not depend on whether target is present, how many duplicates exist, or the array length. That is why the invariant model is stronger than testing a few examples.

## 7. Upper bound and first occurrence

**upperBound(a, target)** is the smallest position i in [0, n] such that a[i] **> target**; if no element is greater, it returns n.

The invariant for `upperBound` is analogous, changing the boundary from **< / ≥** to **≤ / >**:

- Every i < lo has a[i] ≤ target.
- Every i ≥ hi has a[i] > target.
- The interval [lo, hi) is unclassified.

When **a[mid] ≤ target**, assign **lo = mid + 1**; otherwise assign **hi = mid**. On a = [1, 2, 2, 2, 5, 9] and target = 2:

- lowerBound = 1 (start of the run of 2s).
- upperBound = 4 (position right after the run of 2s).
- Number of elements equal to 2 is **upperBound − lowerBound = 3**.
- The range of indices with value equal to 2 is **[1, 4)**.

To find the **first occurrence index of target**, compute i = lowerBound(a, target), then check **i < n and a[i] == target**. If true, return i; otherwise return −1. Never access a[i] before checking i < n, because i can equal n.

If you want the **last occurrence index**, when upperBound > lowerBound it equals upperBound − 1; if no element equals target, return −1. Defining lower and upper bounds also supports counting, finding insertion positions, and range queries on sorted data.

## 8. Standalone runnable Java 17+ program

Save the code below verbatim into **`BinarySearchIntervals.java`**. The methods require a nondecreasing `int` array; they throw `IllegalArgumentException` when the array is null. The program does not mutate the caller's array. The **`verifySmallArrays`** helper generates arrays over `{-1, 0, 1}`, sorts each, and cross-checks binary search results against linear scanning; this is auxiliary testing, not part of the search functions' own complexity.

~~~java
import java.util.Arrays;

public final class BinarySearchIntervals {
    private BinarySearchIntervals() {
    }

    private static void requireArray(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }
    }

    public static int lowerBound(int[] values, int target) {
        requireArray(values);
        int lo = 0;
        int hi = values.length;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (values[mid] < target) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    public static int upperBound(int[] values, int target) {
        requireArray(values);
        int lo = 0;
        int hi = values.length;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (values[mid] <= target) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    public static int firstIndex(int[] values, int target) {
        int index = lowerBound(values, target);
        if (index < values.length && values[index] == target) {
            return index;
        }
        return -1;
    }

    public static int count(int[] values, int target) {
        return upperBound(values, target) - lowerBound(values, target);
    }

    private static void verifySmallArrays() {
        int checked = 0;
        for (int length = 0; length <= 5; length++) {
            int combinations = 1;
            for (int i = 0; i < length; i++) {
                combinations *= 3;
            }

            for (int encoded = 0; encoded < combinations; encoded++) {
                int[] sample = new int[length];
                int remaining = encoded;
                for (int i = 0; i < length; i++) {
                    sample[i] = remaining % 3 - 1;
                    remaining /= 3;
                }
                Arrays.sort(sample);

                for (int target = -2; target <= 2; target++) {
                    int expectedLower = 0;
                    while (expectedLower < sample.length
                            && sample[expectedLower] < target) {
                        expectedLower++;
                    }

                    int expectedUpper = expectedLower;
                    while (expectedUpper < sample.length
                            && sample[expectedUpper] <= target) {
                        expectedUpper++;
                    }

                    int expectedFirst = expectedLower < expectedUpper
                            ? expectedLower : -1;

                    if (lowerBound(sample, target) != expectedLower
                            || upperBound(sample, target) != expectedUpper
                            || firstIndex(sample, target) != expectedFirst
                            || count(sample, target)
                                != expectedUpper - expectedLower) {
                        throw new AssertionError(
                            "Mismatch: " + Arrays.toString(sample)
                            + ", target=" + target
                        );
                    }
                    checked++;
                }
            }
        }
        System.out.println("Verified " + checked + " cases: PASS");
    }

    public static void main(String[] args) {
        int[] data = {1, 2, 2, 2, 5, 9};
        System.out.println("lowerBound(2) = " + lowerBound(data, 2));
        System.out.println("upperBound(2) = " + upperBound(data, 2));
        System.out.println("firstIndex(2) = " + firstIndex(data, 2));
        System.out.println("count(2) = " + count(data, 2));
        System.out.println("lowerBound(3) = " + lowerBound(data, 3));
        System.out.println("firstIndex(3) = " + firstIndex(data, 3));
        System.out.println("lowerBound(0) = " + lowerBound(data, 0));
        System.out.println("lowerBound(10) = " + lowerBound(data, 10));
        System.out.println("firstIndex(empty) = "
                + firstIndex(new int[0], 7));
        int[] extremes = {Integer.MIN_VALUE, Integer.MAX_VALUE};
        System.out.println("firstIndex(MAX) = "
                + firstIndex(extremes, Integer.MAX_VALUE));
        verifySmallArrays();
    }
}
~~~

Compile and run commands in the folder containing the file:

~~~bash
javac BinarySearchIntervals.java
java BinarySearchIntervals
~~~

Exact output:

~~~text
lowerBound(2) = 1
upperBound(2) = 4
firstIndex(2) = 1
count(2) = 3
lowerBound(3) = 4
firstIndex(3) = -1
lowerBound(0) = 0
lowerBound(10) = 6
firstIndex(empty) = -1
firstIndex(MAX) = 1
Verified 1820 cases: PASS
~~~

The self-test generates all **1 + 3 + 9 + 27 + 81 + 243 = 364** sequences of length 0 to 5 over the three values, sorts each sequence, and tests 5 targets from −2 to 2. In total there are **364 × 5 = 1,820** checks. Sorted arrays may repeat across different initial permutations, which does not invalidate the check count. The independent reference check uses linear scanning, catching errors in lower bound, upper bound, `-1` returns, and occurrence counts.

## 9. Important boundary cases

| Case | Data | Expected result | Bug it can catch |
| --- | --- | --- | --- |
| Empty array | [], target = 2 | lowerBound = 0; firstIndex = −1 | Reading a[0] or wrong loop handling |
| Single element, match | [5], target = 5 | lowerBound = 0; upperBound = 1 | Boundary bug with single candidate |
| Single element, miss | [5], target = 4 | lowerBound = 0; firstIndex = −1 | Confusing insertion point with found index |
| All duplicates | [2, 2, 2], target = 2 | lowerBound = 0; upperBound = 3 | Stopping at an arbitrary matching element |
| Target smallest | [1, 2, 5], target = 0 | lowerBound = 0 | Missing start boundary |
| Target larger than all | [1, 2, 5], target = 6 | lowerBound = 3 | Accessing a[n] |
| Target between two values | [1, 2, 5], target = 3 | lowerBound = 2; firstIndex = −1 | Failing to distinguish existence from insertion point |
| Negative numbers | [−5, −2, 0, 4], target = −2 | firstIndex = 1 | Assuming values must be positive |
| At int extremes | [MIN_VALUE, MAX_VALUE], target = MAX_VALUE | firstIndex = 1 | Wrong mid calculation or comparison |
| Unsorted array | [5, 1, 3] | Outside precondition | Cannot use result to judge algorithm correctness |
| Null array | null | IllegalArgumentException | Missing input contract |

Do not test only cases where target is present. The branch returning n and the empty array case are frequent sources of out-of-bounds bugs. For extreme values, use `Integer.MIN_VALUE` and `Integer.MAX_VALUE` in Java to test midpoint computation and comparison.

## 10. Distinguishing the two interval conventions to avoid bugs

Another style uses a **closed interval [lo, hi]** initialized with lo = 0, hi = n − 1. For finding **one** matching value, the loop is typically **`while (lo <= hi)`**, and when a[mid] is greater than target, we set hi = mid − 1. This convention can be correct, but its invariant and return value must be designed specifically for it.

Comparison table:

| Aspect | Half-open [lo, hi) of this lesson | Closed [lo, hi] for arbitrary position search |
| --- | --- | --- |
| Initialization | lo = 0, hi = n | lo = 0, hi = n − 1 |
| Continuation | lo < hi | lo <= hi |
| Discard left half | lo = mid + 1 | lo = mid + 1 |
| Discard right half | hi = mid | hi = mid − 1 |
| Stopping state | lo = hi | lo > hi |
| Typical output | Boundary/insertion position or lower bound | An index with value equal to target, or −1 |

**Do not mix rows in the table.** For instance, replacing hi = mid with hi = mid − 1 while keeping the lower-bound reasoning can discard mid even when mid is the answer. Conversely, in a closed interval where you update hi = mid and loop while lo <= hi, the state lo = hi = mid can loop forever.

Whichever convention you choose, write down the invariant and define the meaning of each boundary before translating pseudocode into code.

## 11. Complexity and conditions for achieving O(log n)

Each loop iteration performs only a few index operations and one comparison against a[mid], while shrinking the unclassified range by roughly half. Therefore:

- **Time:** O(log(n + 1)) for all n ≥ 0, commonly written as **O(log n)** when n ≥ 1.
- **Auxiliary space:** O(1), since iterative search stores only a few integer variables.
- **lowerBound, upperBound, firstIndex, and count:** each method performs at most a constant number of binary searches, so all are in O(log(n + 1)).

The cost changes if the data must be **sorted beforehand**: sorting with an O(n log n) algorithm and then searching once is usually worse than a linear scan O(n). Binary search shines when data is **already ordered** or when many queries are run on the same ordered dataset. For linked lists that lack O(1) indexed access, fetching the middle element can take extra time; the O(log n) argument here assumes an array with O(1) random access.

**Binary search on answer:** the idea of narrowing an interval also extends to other problems when there is a **monotonic** condition on candidates. For example, if a resource budget is large enough then larger budgets are also enough; given a feasibility check, we can find the smallest budget satisfying the condition. In that case, you must redefine the invariant and the cost of the check function; you do not necessarily compare array element a[mid] directly as in the array examples.

## 12. Self-check workflow when writing binary search

1. **Lock down output:** do you need any position equal to target, the first position, upper bound, or insertion point?
2. **State preconditions:** is the data sorted under the right comparison order; are duplicates allowed?
3. **Pick an interval convention:** [lo, hi) or [lo, hi]; note clearly which endpoints are included.
4. **Write the loop-start invariant:** what properties hold for elements to the left and right?
5. **Prove each elimination branch:** from monotonicity, why can no answer lie in the discarded part?
6. **Prove interval shrinkage:** can the loop hit a state like lo = mid without shrinking further?
7. **Specify termination state:** does lo/hi represent the found index or insertion boundary? Does existence need verification?
8. **Automated testing:** empty, single element, duplicates, missing, start/end, int extremes; cross-check against linear scan on many small sorted arrays.

**Exercise:** implement `lastIndex` using `upperBound` and `lowerBound`, returning −1 if target does not exist. Then write tests with [2, 2, 2], [1, 3, 5], an empty array, and a single element. Explain via the invariant why the index `upperBound − 1` must be checked to avoid returning an invalid position when target is absent from the array.

The crux of binary search is **an interval invariant that explains every elimination decision**. Once the invariant is stated accurately, boundary updates, duplicate handling, and termination conditions all become provable logical consequences rather than formulas to memorize.