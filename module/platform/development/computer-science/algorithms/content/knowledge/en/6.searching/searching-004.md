# Closed vs. Half-Open Intervals and Updating Both Boundaries

In **binary search** algorithms, the idea "discard about half the data each step" is not enough to write a correct program. We also have to decide **which candidate set the two left/right boundaries represent**, what the loop condition is, whether the middle element is kept or discarded, and what result is returned after the two boundaries meet.

Two common conventions are the **closed interval [left, right]** and the **half-open interval [left, right)**. Both are correct when used consistently. Bugs usually come from taking the initialization of one convention and combining it with the stopping condition or update formula of the other.

This lesson focuses on writing, proving, and verifying updates to **left** and **right** in search problems, especially finding the first or last position satisfying a condition.

## 1. Two ways to describe the candidate interval

Suppose a is an array of n elements, indexed from 0 to n − 1.

| Convention | Candidate index set | Length | Empty when | Entire array |
| --- | --- | --- | --- | --- |
| Closed [l, r] | l, l+1, ..., r | r − l + 1 if l ≤ r | l > r | l = 0, r = n − 1 |
| Half-open [l, r) | l, l+1, ..., r−1 | r − l | l = r | l = 0, r = n |

**Closed interval [l, r]** contains both endpoints. When only one candidate remains, l = r, and the loop must still get a chance to inspect that element. To discard the middle position on the right side, set r = mid − 1; to discard it on the left side, set l = mid + 1.

**Half-open interval [l, r)** contains l but **excludes r**. When only one candidate remains, r = l + 1. When you want to **keep mid as a candidate** on the right side, set r = mid; when you are certain mid cannot be the answer and want to discard everything on the left up through mid, set l = mid + 1.

Example with n = 5:

~~~text
Array indices:      0   1   2   3   4
Closed interval:   [1, 3]  -> 1, 2, 3
Half-open:         [1, 4)  -> 1, 2, 3
Empty closed:      [2, 1]
Empty half-open:   [2, 2)
~~~

The two intervals [1, 3] and [1, 4) describe **the exact same set of indices**. Yet their right boundary values differ. When changing conventions, every place that touches the right boundary must be adjusted: initialization, termination condition, mid calculation, updates, meaning of the result, and tests.

**Rule of thumb:** explicitly state the candidate set in interval notation right before the loop; derive the update statements from it. Never memorize an if/else template without understanding what the interval means.

## 2. Simple case: finding a value equal to x

Suppose array a **is sorted nondecreasingly**: a[i] ≤ a[i+1]. The goal is to find **any position** containing x; if absent, return −1. This is **exact match**, different from finding the first position with value ≥ x when duplicates appear.

### 2.1. Closed interval [left, right]

Initialize left = 0, right = n − 1. While left ≤ right, the interval has at least one candidate.

~~~text
left = 0
right = n - 1

while left <= right:
    mid = left + (right - left) / 2
    if a[mid] == x:
        return mid
    else if a[mid] < x:
        left = mid + 1
    else:
        right = mid - 1

return -1
~~~

When a[mid] < x, because the array is sorted, all indices ≤ mid hold values < x; that whole part can be discarded. When a[mid] > x, all indices ≥ mid hold values > x; that whole part can be discarded. Since mid **has already been checked not equal to x**, both branches discard mid.

With n = 0, right = −1, the loop does not run and the result is −1. With one element, left = right = 0, so the condition **left ≤ right** still allows checking the sole element.

**Note:** if multiple elements equal x, this snippet may return whichever matching index is hit first. It does not guarantee the first matching index.

### 2.2. Half-open interval [left, right)

Initialize left = 0, right = n and loop while left < right.

~~~text
left = 0
right = n

while left < right:
    mid = left + (right - left) / 2
    if a[mid] == x:
        return mid
    else if a[mid] < x:
        left = mid + 1
    else:
        right = mid

return -1
~~~

In the a[mid] > x branch, setting right = mid makes the new interval [left, mid); **mid is no longer in the candidate set** even without writing mid − 1. This follows from the exclusive right endpoint. Since mid < right in every iteration, the interval size shrinks. When a[mid] < x, discard mid and everything to its left with left = mid + 1.

Both versions find the exact same kind of result, though their right-boundary update differs. On an unsorted array, concluding "we can discard half the interval" is invalid.

## 3. Finding boundaries matters more than finding one element

In many problems, the real question is not "does x exist?" but rather:

- **lower_bound(x):** first position with a[i] ≥ x.
- **upper_bound(x):** first position with a[i] > x.
- **last_less(x):** last position with a[i] < x.
- **last_less_or_equal(x):** last position with a[i] ≤ x.

In a sorted array, the positions satisfying an inequality form **a contiguous segment**. We can locate the boundary between two groups without scanning the whole array.

Return conventions:
- If no position satisfies a **first** condition, return **n**, the insertion position right after the last element.
- If no position satisfies a **last** condition, return **−1**, the virtual position right before the first element.
- Both −1 and n are **logical boundary index values**; never use them directly to access a[−1] or a[n].

Take a = [1, 2, 2, 2, 5] and x = 2:

~~~text
Index:            0   1   2   3   4
Value:            1   2   2   2   5
a[i] < 2:         T   F   F   F   F
a[i] >= 2:        F   T   T   T   T
a[i] <= 2:        T   T   T   T   F
a[i] > 2:         F   F   F   F   T

lower_bound(2) = 1
upper_bound(2) = 4
Occurrences of 2 = 4 - 1 = 3
Last position with a[i] < 2 = 1 - 1 = 0
Last position with a[i] <= 2 = 4 - 1 = 3
~~~

Core point: the predicates a[i] ≥ x and a[i] > x switch from **false to true** once as i increases. That is the **monotonicity** condition for finding the first position satisfying a predicate.

## 4. Lower bound with a half-open interval

Specification: given a sorted nondecreasingly, find the smallest index i such that a[i] ≥ x; if none exists, return n.

~~~text
left = 0
right = n

while left < right:
    mid = left + (right - left) / 2
    if a[mid] < x:
        left = mid + 1
    else:
        right = mid

return left
~~~

### Why are the update branches different from exact match?

- If a[mid] < x, **mid is definitely not the solution**. All indices ≤ mid cannot be the solution either, so set left = mid + 1.
- If a[mid] ≥ x, **mid could be the very first solution**. We must not discard mid. With [left, right), setting right = mid keeps mid as an uncrossed right boundary: the new interval is [left, mid), which at first glance excludes mid, so why is it right?

Clarification: the lower bound above uses [left, right) as **the interval of positions still needing inspection**, while `right` simultaneously serves as **the smallest known valid answer bound**. If a[mid] ≥ x, `right = mid` records mid as a valid answer bound. Although mid is no longer inside [left, right) for further checking, it is still held in the **variable `right`**; the algorithm simply checks whether there is any valid position smaller than mid. When left = right, it returns this boundary index.

An even **cleaner and more convenient invariant formulation**:
1. Every index i < left has a[i] < x.
2. Every index i satisfying right ≤ i < n has a[i] ≥ x.
3. 0 ≤ left ≤ right ≤ n.

Thus [left, right) is the **unclassified region** between two known regions. When checking mid:
- If a[mid] < x, all of [left, mid] belongs to the false region, so advance left to mid + 1.
- If a[mid] ≥ x, all of [mid, right) belongs to the true region, so pull right back to mid.

Each iteration shrinks the unclassified interval; the invariant stays true. When left = right, every position before left is false and every position from left to the end is true, so left is the first index satisfying the condition (or n when all are false).

### Step-by-step trace

With a = [1, 2, 2, 2, 5], x = 2:

| Step | left | right | mid | a[mid] | Update |
| --- | ---: | ---: | ---: | ---: | --- |
| Init | 0 | 5 | – | – | Unclassified region [0, 5) |
| 1 | 0 | 5 | 2 | 2 | a[mid] ≥ 2 → right = 2 |
| 2 | 0 | 2 | 1 | 2 | a[mid] ≥ 2 → right = 1 |
| 3 | 0 | 1 | 0 | 1 | a[mid] < 2 → left = 1 |
| End | 1 | 1 | – | – | Return 1 |

The sequence has several elements equal to 2, yet the result is the **first position**, not an arbitrary index of value 2.

## 5. Same problem with a closed interval

Still finding `lower_bound`, but this time using the unclassified closed interval **[left, right]** with right = n − 1.

~~~text
left = 0
right = n - 1

while left <= right:
    mid = left + (right - left) / 2
    if a[mid] < x:
        left = mid + 1
    else:
        right = mid - 1

return left
~~~

Because every position ≥ mid has already been determined to have value ≥ x, the second branch can skip re-checking mid and set right = mid − 1. The fact that "positions from mid onward are true" is captured by the invariant:

1. Every index i < left has a[i] < x.
2. Every index i > right and i < n has a[i] ≥ x.
3. 0 ≤ left ≤ right + 1 ≤ n, noting that when right = −1, right + 1 = 0 is still valid.

When the loop finishes, left = right + 1; positions before left are false, while positions from left onward are true. Therefore **`return left`** is exact. No separate `answer` variable is needed.

Following the same example:

| Step | left | right | mid | a[mid] | Update |
| --- | ---: | ---: | ---: | ---: | --- |
| Init | 0 | 4 | – | – | [0, 4] |
| 1 | 0 | 4 | 2 | 2 | right = 1 |
| 2 | 0 | 1 | 0 | 1 | left = 1 |
| 3 | 1 | 1 | 1 | 2 | right = 0 |
| End | 1 | 0 | – | – | Return left = 1 |

**Direct comparison on the true branch:**
- Half-open [left, right): **right = mid**.
- Closed [left, right]: **right = mid − 1**.

Both retain enough information about the answer. However, using **right = mid − 1** in the half-open algorithm can accidentally drop the first candidate; using **right = mid** with the closed-interval condition **left ≤ right** can loop infinitely when left = right = mid and a[mid] ≥ x remains true.

## 6. Upper bound and other boundaries

To find the first position with a[i] > x, simply change the branching condition:

~~~text
left = 0
right = n

while left < right:
    mid = left + (right - left) / 2
    if a[mid] <= x:
        left = mid + 1
    else:
        right = mid

return left
~~~

That is **`upper_bound`**. Comparing the two functions:

| Function | Condition advancing left | Result |
| --- | --- | --- |
| lower_bound(x) | a[mid] < x | First position with a[i] ≥ x |
| upper_bound(x) | a[mid] ≤ x | First position with a[i] > x |

If the array is sorted nondecreasingly:
- Number of elements **less than x** = lower_bound(x).
- Number of elements **less than or equal to x** = upper_bound(x).
- Number of elements **equal to x** = upper_bound(x) − lower_bound(x).
- Last position with value **less than x** = lower_bound(x) − 1.
- Last position with value **≤ x** = upper_bound(x) − 1.
- Whether x appears: lower_bound(x) < n **and** a[lower_bound(x)] == x; check index validity before accessing.

There is no need to invent complex custom search loops for each variant if they can be derived from the two standard boundaries.

### When do we use a right-biased mid?

Another variant maintains a closed segment of **final candidates that may still be true** and updates `left = mid` when mid remains a candidate. If you use `mid = floor((left + right)/2)` when `left + 1 = right`, you get `mid = left`; the statement `left = mid` **does not move the boundary**, causing an infinite loop.

To find the **last true position** in a true → false predicate sequence, a safe approach is usually to find the **first false** position and subtract 1. If you must use the **`left = mid`** template to retain mid, choose the **right-biased mid**:

~~~text
mid = left + (right - left + 1) / 2
~~~

and you must define the corresponding invariant and termination condition. This formula is no substitute for a proof: it merely ensures `mid > left` when `left < right`, so the `left = mid` branch makes progress. For foundational lessons, deriving the last boundary from `lower_bound`/`upper_bound` is usually easier to understand and less error-prone.

## 7. Java 17: two conventions, two boundaries, and differential testing

The program below includes:
- Lower bound using a **half-open interval**.
- Lower bound using a **closed interval**.
- Upper bound using a **half-open interval**.
- Finding any position equal to x using a **closed interval**.
- Linear solutions as a **reference oracle** across many small sorted arrays.

~~~java
import java.util.Arrays;

public class BinarySearchIntervalsDemo {
    static int lowerHalfOpen(int[] a, int x) {
        int left = 0;
        int right = a.length;
        while (left < right) {
            int mid = left + (right - left) / 2;
            if (a[mid] < x) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }
        return left;
    }

    static int lowerClosed(int[] a, int x) {
        int left = 0;
        int right = a.length - 1;
        while (left <= right) {
            int mid = left + (right - left) / 2;
            if (a[mid] < x) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        return left;
    }

    static int upperHalfOpen(int[] a, int x) {
        int left = 0;
        int right = a.length;
        while (left < right) {
            int mid = left + (right - left) / 2;
            if (a[mid] <= x) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }
        return left;
    }

    static int exactClosed(int[] a, int x) {
        int left = 0;
        int right = a.length - 1;
        while (left <= right) {
            int mid = left + (right - left) / 2;
            if (a[mid] == x) {
                return mid;
            }
            if (a[mid] < x) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        return -1;
    }

    static int linearLower(int[] a, int x) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] >= x) {
                return i;
            }
        }
        return a.length;
    }

    static int linearUpper(int[] a, int x) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] > x) {
                return i;
            }
        }
        return a.length;
    }

    static int checked = 0;

    static void verifyArray(int[] a) {
        for (int x = -2; x <= 2; x++) {
            int expectedLower = linearLower(a, x);
            int expectedUpper = linearUpper(a, x);
            if (lowerHalfOpen(a, x) != expectedLower
                    || lowerClosed(a, x) != expectedLower
                    || upperHalfOpen(a, x) != expectedUpper) {
                throw new AssertionError(
                    "a=" + Arrays.toString(a) + ", x=" + x
                );
            }
            checked++;
        }
    }

    // Generate all nondecreasing arrays of length 0..4 over {-1, 0, 1}.
    static void enumerateSorted(int[] a, int index, int minDigit) {
        if (index == a.length) {
            verifyArray(a);
            return;
        }
        for (int digit = minDigit; digit <= 2; digit++) {
            a[index] = digit - 1;
            enumerateSorted(a, index + 1, digit);
        }
    }

    static void show(int[] a, int x) {
        int lb = lowerHalfOpen(a, x);
        int ub = upperHalfOpen(a, x);
        if (lb != lowerClosed(a, x)) {
            throw new AssertionError("Different lower bounds");
        }
        System.out.println("x=" + x + " lower=" + lb
                + " upper=" + ub + " count=" + (ub - lb));
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 2, 2, 5};
        System.out.println("a=" + Arrays.toString(a));
        show(a, 0);
        show(a, 2);
        show(a, 3);
        show(a, 9);

        System.out.println("exact(5)=" + exactClosed(a, 5));
        System.out.println("exact(4)=" + exactClosed(a, 4));
        System.out.println("emptyLower="
                + lowerHalfOpen(new int[0], 2));

        for (int n = 0; n <= 4; n++) {
            enumerateSorted(new int[n], 0, 0);
        }
        System.out.println("checked=" + checked);
    }
}
~~~

Save to **BinarySearchIntervalsDemo.java**, then run:

~~~bash
javac BinarySearchIntervalsDemo.java
java BinarySearchIntervalsDemo
~~~

Exact output:

~~~text
a=[1, 2, 2, 2, 5]
x=0 lower=0 upper=0 count=0
x=2 lower=1 upper=4 count=3
x=3 lower=4 upper=4 count=0
x=9 lower=5 upper=5 count=0
exact(5)=4
exact(4)=-1
emptyLower=0
checked=175
~~~

**Why 175 checks?** For each length n from 0 to 4, the number of nondecreasing arrays over three values −1, 0, 1 is C(n + 2, 2), equal to 1, 3, 6, 10, 15 respectively. That totals 35 arrays. Each array is tested with 5 queries x from −2 to 2, giving **35 × 5 = 175** checks. Both lower-bound implementations and the upper-bound implementation are compared against independent linear scans.

This small exhaustive test catches many boundary errors, yet covers only the finite generated domain. The proof for all valid arrays must still rely on the **invariant**, interval shrinkage on every iteration, and the sortedness of the input.

In the example, `exact(5)` has only one matching position so it returns 4; `exact(4)` is absent so it returns −1. For x = 2, do not expect `exactClosed` to always return 1: that is the **find one matching position** problem, different from lower bound.

## 8. Boundary cases that determine correctness

Given array a sorted nondecreasingly:

| Input | lower_bound | upper_bound | What to verify |
| --- | ---: | ---: | --- |
| a = [], x = 7 | 0 | 0 | Do not access a[0] when empty |
| a = [5], x = 4 | 0 | 0 | Single-element input greater than x |
| a = [5], x = 5 | 0 | 1 | Distinguish ≥ and > |
| a = [5], x = 6 | 1 | 1 | Return n when no element qualifies |
| a = [2, 2, 2], x = 2 | 0 | 3 | All elements duplicate |
| a = [1, 3], x = 2 | 1 | 1 | Insertion point even when x is absent |
| a = [-4, -1, 3], x = -2 | 1 | 1 | Negative numbers, still sorted properly |
| a = [1, 2, 2, 2, 5], x = 2 | 1 | 4 | Multiple values equal to x |
| a = [1, 2, 2, 2, 5], x = 9 | 5 | 5 | Boundary return equal to n |

Several particularly important tests:
- **Only one candidate left:** closed interval has left = right; half-open has right = left + 1. Make sure the loop still handles this case properly.
- **Empty array:** initial closed interval [0, −1] is empty; half-open [0, 0) is empty.
- **No value satisfies predicate:** `lower_bound` and `upper_bound` can both return n. Do not read a[n].
- **All values satisfy predicate:** the first boundary is 0. Do not read a[−1] when computing the preceding position.
- **Duplicate values:** the best test to distinguish `<` and `≤`.
- **Data with extreme `int` values:** compare a[mid] with x directly without subtracting two values, avoiding overflow from difference-based comparators.

If a problem guarantees n ≥ 1, an empty array is not a valid input under **that specification**, though it can still be used to check library defensiveness when supporting n = 0 is desired.

## 9. Common boundary-update mistakes

### 9.1. Using the closed-interval condition for a half-open interval

A half-open segment initializes right = n; if you still loop with left ≤ right, when left = right = n you can compute mid = n and access a[n], going out of bounds. For a half-open interval, use **left < right** in the two algorithms above.

### 9.2. Keeping mid in a non-progressing branch

Suppose you are finding the first true value on [left, right) and write right = mid − 1 when the condition is true. When the element at mid is itself the first true value, subtracting 1 can discard the answer. It must be **right = mid**.

Conversely, with closed [left, right] and `while left <= right`, if the true branch sets right = mid without returning, when left = right = mid, right does not change; the loop never terminates.

### 9.3. Accidentally skipping the last element due to stopping condition

If using a closed segment but looping **`while left < right`**, when only one candidate remains (left = right) the loop exits before processing it. In exact match search, this can return "not found" even when that last element equals x.

### 9.4. Confusing `<` and `≤`

For lower bound, the condition advancing left is **a[mid] < x**. Changing it to **a[mid] ≤ x** turns the algorithm into upper bound.

The smallest possible counterexample is a = [2], x = 2:
- correct `lower_bound` = 0;
- version using `≤` returns 1.

### 9.5. Computing mid causing overflow

Writing:

~~~text
mid = (left + right) / 2
~~~

can overflow `int` when `left + right` exceeds `Integer.MAX_VALUE`. When `0 ≤ left ≤ right` and both boundaries are valid indices within the considered range, prefer:

~~~text
mid = left + (right - left) / 2
~~~

In binary search over a **value domain** that can include negative numbers, huge positive numbers, or `long` endpoints, design a midpoint calculation that does not overflow at any intermediate step, or use a wider type. The formula above is safe for nonnegative index boundaries under the stated constraints, not a blanket guarantee for any arbitrary pair of integers.

### 9.6. Not proving monotonicity

Boundary binary search requires the predicate to follow false → true or true → false in traversal order. For example, on the **unsorted** array [3, 1, 2] and condition a[i] ≥ 2, the predicate sequence is true → false → true, so there is no single boundary for the interval-halving rules to work. This input violates the **sorted array precondition**, not a counterexample disproving the algorithm on valid inputs.

## 10. A workflow to derive update branches instead of memorizing

You can design a binary search loop from scratch using these questions:

1. **What is the answer?** An element equal to x, the first true position, the last true position, or an optimal value?
2. **What is the current candidate set?** Write out [left, right] or [left, right); can r equal n?
3. **What invariant holds?** Positions discarded on the left/right must be clearly classified and unable to contain the target solution.
4. **After checking mid, what is definitely false?** Discard mid only if mid cannot be the answer. If mid can be the answer, preserve it at a boundary or in an `answer` variable.
5. **Does every branch shrink the interval?** Ensure the stopping condition is brought closer after every iteration.
6. **At termination, how do left and right relate?** Closed interval is empty when left = right + 1; half-open is empty when left = right. The return value must match the postcondition, including 0, −1, or n.
7. **Trace small edge cases:** n = 0, n = 1, duplicates, none matching, all matching, x outside both ends, and value right on the threshold.

A universal setup for boundary searching:

~~~text
P(0), P(1), ..., P(n-1)
F, F, ..., F, T, T, ..., T
                 ^
             first true
~~~

We can use the half-open template:

~~~text
left = 0
right = n

while left < right:
    mid = left + (right - left) / 2
    if P(mid) == false:
        left = mid + 1
    else:
        right = mid

return left
~~~

If **no true exists**, return n; if **all true**, return 0. This template applies to many "find the first index satisfying a condition" problems, not limited to searching an array. However, **P must be monotonic** and computing P(mid) must conform to the specification.

### Binary search on the answer

Sometimes mid is not an array index but a **candidate value** for an optimization goal. For instance, finding the minimum capacity sufficient to finish a job; P(capacity) is "can complete with this capacity", typically false → true. You similarly need to determine the candidate range, interval convention, monotonicity, and mid updates.

However, numeric bounds can be huge and suffer overflow; in such problems you must control numeric types and arithmetic inside P, especially sums/products of multiple quantities. Do not blindly replace the right bound with max + 1 if max is the maximum value of the numeric type.

## 11. When to choose closed vs. half-open?

Neither convention is asymptotically faster. Both shrink the candidate interval by about half at each step, taking **O(log(n + 1))** comparisons and O(1) auxiliary space in iterative form.

Closed interval [l, r] is straightforward for **finding an element equal to x**: left = 0, right = n − 1, `while left <= right`, discarding mid via ±1 after checking inequality. It also fits when describing a segment where both endpoints are valid indices (if nonempty).

Half-open interval [l, r) is often convenient for **finding insertion points/boundaries**: left = 0, right = n, `while left < right`; returning left can equal n. This matches segment length r − l and many APIs that use half-open ranges.

More importantly, **stick to one convention throughout the entire loop**. Never switch from looping with `left < right` to `left <= right`, or from `right = mid` to `right = mid − 1`, just because you saw a code snippet online.

## 12. Exercises and verification answers

**Exercise 1.** Given a = [1, 2, 2, 2, 5] and x = 2. Determine `lower_bound`, `upper_bound`, the number of occurrences of x, and the last position with value < x.

*Answer:* `lower_bound` = 1, `upper_bound` = 4, occurrence count = 4 − 1 = 3, last position with value < 2 is 0.

**Exercise 2.** In the half-open lower bound algorithm, why must we set `right = mid` instead of `right = mid − 1` when `a[mid] ≥ x`?

*Answer:* mid itself may be the first boundary sought. The variable `right` represents the bound from which all elements are known to satisfy the condition. Setting `right = mid` properly records that bound while continuing to search for an earlier candidate; subtracting 1 could lose the true bound.

**Exercise 3.** Given a = [4], x = 4. Compare the termination states of the two lower-bound variants.

*Answer:* Half-open starts at [0, 1); checks mid = 0, sets right = 0, ends with left = right = 0. Closed starts at [0, 0]; checks mid = 0, sets right = −1, ends with left = 0, right = −1. Both return 0.

**Exercise 4.** Given a = [1, 3, 5], x = 4. Why is `lower_bound` equal to 2 even though `a[2]` is not 4?

*Answer:* That is the first position holding a value ≥ 4 (`a[2] = 5`), and also the insertion position for 4 without breaking order. Lower bound does not require the element to equal x.

**Exercise 5.** A loop uses left = 0, right = n − 1, `while left <= right`; when the condition at mid is true, it sets `right = mid`. Find a small input where the loop makes no progress.

*Answer:* With a = [5] and x = 5 in lower bound, left = right = mid = 0, a[mid] ≥ x, right stays 0; the loop never changes. With a closed interval, we must set `right = mid − 1`.

**Exercise 6.** Write upper bound on a closed interval yourself and verify with a = [], [2], [2, 2], and a = [1, 2, 2, 3].

*Hint:* Initialize left = 0, right = n − 1; when `a[mid] <= x`, set `left = mid + 1`; otherwise `right = mid − 1`; return `left`. This condition finds the first position with `a[i] > x`.

## Key takeaways

- **Closed interval [left, right]:** usually initialized as [0, n − 1], loops with **left ≤ right**, discards mid on the right via **right = mid − 1**.
- **Half-open interval [left, right):** usually initialized as [0, n), loops with **left < right**, and when mid is on the true side of the boundary uses **right = mid**.
- When the condition at mid definitely fails for the first boundary, set **left = mid + 1**.
- **Lower bound** uses **a[mid] < x** to move left; **upper bound** uses **a[mid] ≤ x**.
- Verify monotonicity, invariant, progress, and empty/single-element/duplicate/not-found cases before trusting a boundary-update formula.
- Return values 0, −1, or n can be **valid logical boundaries**; always check bounds before accessing the array.