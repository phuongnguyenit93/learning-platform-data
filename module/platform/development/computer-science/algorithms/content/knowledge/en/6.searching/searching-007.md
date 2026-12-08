# Finding Insertion Positions and Handling Duplicates

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **finding an element**, **finding an insertion position**, **finding first/last occurrence positions**, and **counting duplicate elements** in a sorted sequence.
2. Understand precisely the two boundary functions **lower bound** (first position with value greater than or equal to the key) and **upper bound** (first position with value greater than the key).
3. Use the half-open interval `[lower, upper)` to locate the entire group of equal elements without scanning the whole sequence.
4. Explicitly choose a policy to **insert before** or **insert after** elements with equal keys while preserving order and data.
5. Implement in Java 17+ with safe indexing, explain invariants, termination, complexity, and test boundary cases.

## 1. Why can "find position" have multiple answers?

Consider an integer array **sorted nondecreasingly**:

```text
Value:  1   2   2   2   4   7
Index:  0   1   2   3   4   5
```

For search key `x = 2`, three indices hold the same value: `1`, `2`, and `3`.

- "**Is there an element equal to 2?**" requires only a Boolean value.
- "**Find a position containing 2**" allows returning `1`, `2`, or `3` if the specification does not require a specific one.
- "**First position of 2**" must be `1`.
- "**Last position of 2**" must be `3`.
- "**Occurrence count of 2**" equals `3`.
- "**Where to insert 2 so the array stays sorted?**" has several valid positions: from `1` to `4`, depending on the duplicate-handling policy.

Standard binary search can locate **an** index matching the key, but with duplicates that index is not necessarily the first or last occurrence. For deterministic results suitable for testing and API integration, we must specify the exact boundary position to find.

In this lesson, indexing starts at **0**, sequences are sorted **nondecreasingly** (allowing duplicates), and every index interval `[L, R)` means: **inclusive of L, exclusive of R**.

## 2. Two fundamental boundary positions

Given an array `a` of length `n` sorted such that:

\[
a[0]\le a[1]\le\cdots\le a[n-1].
\]

For a key `x`, define:

**Lower bound — `lowerBound(a, x)`:**

\[
L=\min\{i\in[0,n)\mid a[i]\ge x\},
\]

and if no index qualifies, `L = n`. That is the **first position holding an element greater than or equal to x**; it is also the first position where `x` can be inserted **before elements equal to x**.

**Upper bound — `upperBound(a, x)`:**

\[
U=\min\{i\in[0,n)\mid a[i]>x\},
\]

and if no index qualifies, `U = n`. That is the **first position holding an element greater than x**; it is also the first position where `x` can be inserted **after all elements equal to x**.

Both functions **always return an index from `0` to `n`**, even when the key is not found. Value `n` is the insertion position **after the last element**, not an index you can read via `a[n]`.

Example array `a = [1, 2, 2, 2, 4, 7]`:

| Key `x` | `lowerBound` (L) | `upperBound` (U) | Equal-key group `[L,U)` | Occurrence count |
| ---: | ---: | ---: | --- | ---: |
| 0 | 0 | 0 | Empty | 0 |
| 1 | 0 | 1 | `[0,1)` | 1 |
| 2 | 1 | 4 | `[1,4)` | 3 |
| 3 | 4 | 4 | Empty | 0 |
| 4 | 4 | 5 | `[4,5)` | 1 |
| 7 | 5 | 6 | `[5,6)` | 1 |
| 8 | 6 | 6 | Empty | 0 |

For `x=2`, visualize the two bounds:

```text
          lowerBound=1         upperBound=4
               |                  |
Index     0    1    2    3    4    5
Value     1    2    2    2    4    7
          <x   =x   =x   =x   >x   >x
               [ group equal to x )
```

For `x=3`, there is no element equal to 3, yet **both bounds are 4**; inserting 3 at index 4 produces `[1,2,2,2,3,4,7]`.

### Formulas derived from the two bounds

Let `L = lowerBound(a, x)` and `U = upperBound(a, x)`:

| Requirement | Result / condition |
| --- | --- |
| Does an element equal `x` exist? | `L < n && a[L] == x`; check `L < n` before reading `a[L]` |
| First position equal to `x` | `L`, if present; otherwise return "not found" convention, e.g., `-1` |
| Last position equal to `x` | `U - 1`, **only when `U > L`** |
| Number of elements equal to `x` | `U - L` |
| All positions equal to `x` | Indices in `[L, U)` |
| First position with value `>= x` | `L`, can equal `n` if absent |
| First position with value `> x` | `U`, can equal `n` if absent |
| Last position with value `< x` | `L - 1`, if `L > 0` |
| Last position with value `<= x` | `U - 1`, if `U > 0` |
| Position to insert `x` before equal values | `L` |
| Position to insert `x` after equal values | `U` |

Note: when **key `x` is absent**, `L=U` and `[L,U)` is empty. Then `U-1` may point to an element **smaller than** `x`, so never apply the "last position equal to key" formula without first checking `U>L`.

For an **empty array** `n=0`, both functions return `0`; reading `a[0]` would fail, whereas inserting at position `0` is completely valid.

## 3. Why does binary search work?

Both boundary functions rely on the **monotonicity** of a predicate on a sorted array.

For lower bound, partition positions into two regions:

```text
Positions with a[i] < x  | Positions with a[i] >= x
        false            |          true
-------------------------|---------------------
                   lowerBound
```

Because the array is sorted nondecreasingly, once a value `>=x` is reached, every element to its right is also `>=x`. We want the **false → true boundary**, or `n` if no true exists.

For upper bound, just change the predicate:

```text
Positions with a[i] <= x | Positions with a[i] > x
        false            |          true
-------------------------|---------------------
                   upperBound
```

Binary search does not need to inspect every element: at `mid`, one comparison suffices to discard either the left interval or the right interval. However, that holds only when **the false region and true region do not interleave**.

**Critical precondition:** the entire sequence must be sorted under the **same comparison rule as the query**. Sequence `[2,1,2,4]` violates the ascending precondition; the code may still run, but results are not guaranteed.

### Half-open search interval convention

Use `lo` and `hi` to represent the still-undetermined interval `[lo, hi)`.

- Initially `lo = 0`, `hi = n`.
- Inside the loop, `0 <= lo <= hi <= n` always holds.
- Pick `mid = lo + (hi - lo) / 2`. This formula avoids direct addition `lo + hi` which can overflow integers in general algorithms.
- For lower bound: if `a[mid] < x`, set `lo = mid + 1`; otherwise set `hi = mid`.
- For upper bound: if `a[mid] <= x`, set `lo = mid + 1`; otherwise set `hi = mid`.
- When `lo == hi`, return `lo`.

**Just a single difference in the comparison condition** (`<` vs. `<=`) changes the boundary found. This is the most error-prone spot when handling duplicate elements.

## 4. Pseudocode for lower bound and upper bound

### 4.1. Lower bound — first element `>=x`

```text
LOWER_BOUND(a, x):
    require: a is sorted nondecreasingly
    lo <- 0
    hi <- length(a)

    while lo < hi:
        mid <- lo + (hi - lo) / 2   // integer division
        if a[mid] < x:
            lo <- mid + 1
        else:
            hi <- mid

    return lo
```

### 4.2. Upper bound — first element `>x`

```text
UPPER_BOUND(a, x):
    require: a is sorted nondecreasingly
    lo <- 0
    hi <- length(a)

    while lo < hi:
        mid <- lo + (hi - lo) / 2
        if a[mid] <= x:
            lo <- mid + 1
        else:
            hi <- mid

    return lo
```

Both functions have **time complexity `O(log(n+1))`** and use **`O(1)` auxiliary space** for arrays supporting `O(1)` indexed access. Calling both to get `[L,U)` remains `O(log(n+1))` time since only two binary searches are run.

If you need to **return all `k` elements equal to the key**, besides the two searches you must iterate or copy `k=U-L` elements; time is then `O(log(n+1)+k)` (excluding any other custom processing costs).

## 5. Step-by-step trace: key with duplicate elements

With `a=[1,2,2,2,4,7]`, `x=2`, we have `n=6`.

**Lower bound:**

| Step | `lo` | `hi` | `mid` | `a[mid]` | Decision |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 6 | 3 | 2 | `2>=2`, set `hi=3` |
| 2 | 0 | 3 | 1 | 2 | `2>=2`, set `hi=1` |
| 3 | 0 | 1 | 0 | 1 | `1<2`, set `lo=1` |

Ends at `lo=hi=1`. First index with value `>=2` is **1**.

**Upper bound:**

| Step | `lo` | `hi` | `mid` | `a[mid]` | Decision |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 6 | 3 | 2 | `2<=2`, set `lo=4` |
| 2 | 4 | 6 | 5 | 7 | `7>2`, set `hi=5` |
| 3 | 4 | 5 | 4 | 4 | `4>2`, set `hi=4` |

Ends at `lo=hi=4`. First index with value `>2` is **4**.

Thus elements equal to 2 occupy the half-open interval **`[1,4)`**, comprising indices 1, 2, 3; the count of elements equal to 2 is `4-1=3`.

## 6. Proving correctness and termination

A boundary-search algorithm must explain why it **never skips past the answer**.

### Lower bound invariant

Throughout the loop, maintain:

1. Positions `i < lo` all have `a[i] < x`.
2. Positions `i >= hi` all have `a[i] >= x`.
3. The sought boundary lies within `[lo, hi]`; `lo` and `hi` can equal `n`.

Initially `lo=0` and `hi=n`, so both classified outer regions are empty and the invariant holds.

If `a[mid] < x`, by nondecreasing order **every position `i <= mid`** has value `< x`. Therefore updating `lo=mid+1` cannot eliminate the first position `>=x`.

If `a[mid] >= x`, by nondecreasing order **every position `i >= mid`** has value `>=x`. Therefore updating `hi=mid` keeps the sought boundary inside the undecided region.

When `lo=hi`, every element **before `lo`** is smaller than `x` and every element **from `lo` onward** is greater than or equal to `x`. Thus `lo` is the lower bound.

### Upper bound invariant

Replace the two classified regions with:

1. Positions `i < lo` all have `a[i] <= x`.
2. Positions `i >= hi` all have `a[i] > x`.

If `a[mid] <= x`, every element before `mid` is also `<=x`, so we can set `lo=mid+1`. If `a[mid]>x`, every element after `mid` is also `>x`, so we set `hi=mid`. When both ends meet, we get the first position `>x`.

### Why does the loop always terminate?

On every iteration `lo<hi` and `mid` lies in `[lo,hi)`. After updating:

- `lo=mid+1` increases `lo` by at least 1, or
- `hi=mid` decreases `hi` by at least 1.

Hence the width `hi-lo` strictly decreases, stays nonnegative, and starts at `n`. The loop must terminate in finitely many steps. Each step discards roughly half the undecided interval, so the step count is logarithmic in `n`.

These proofs apply even when `x` is smaller than all elements (result 0), larger than all elements (result `n`), when all elements are identical, and when the array is empty.

## 7. Insertion position: before or after equal elements?

To **keep the array ascending**, any position `p` satisfying `L <= p <= U` can hold `x` without breaking order **by value**. However, if duplicate elements exist, the chosen position affects record ordering.

Two common deterministic policies:

| Policy | Insertion position | Meaning |
| --- | ---: | --- |
| **Insert before equal group** | `lowerBound(a,x)` | The new element appears before all elements with the same key |
| **Insert after equal group** | `upperBound(a,x)` | The new element appears after all elements with the same key |

In the example with three 2s, inserting another 2 at **index 1** or **index 4** produces the exact same sequence of values `[1,2,2,2,2,4,7]`. Yet for records with distinct identities, the two choices differ in meaning.

Example sequence sorted by **ascending score**:

```text
(An, 70), (Binh, 80), (Chi, 80), (Dung, 90)
```

Inserting `(Em, 80)`:

- Using **lower bound on score**: `An, Em, Binh, Chi, Dung`.
- Using **upper bound on score**: `An, Binh, Chi, Em, Dung`.

If you want to preserve **first-come, first-served order among tied scores**, the policy is typically **insert after the equal group** (upper bound). Then older records stay ahead of newer records within the same key group. This is a business choice regarding stability over insertion time, **not** a mandatory requirement of every sorted insertion.

If each record also has a tie-breaker key `id` and the sequence is sorted by `(score, id)`, then bounds must be searched **under that exact composite key**. Comparing only `score` while assuming `(score,id)` ordering can produce a tie group different from what you intended.

### Does insertion preserve the old data?

There are two common implementations:

- **Create a new array:** allocate length `n+1`, copy prefix `[0,p)`, write `x` at `p`, and copy suffix `[p,n)` shifted right by one position. The original array stays intact.
- **In-place insertion into a buffer with enough capacity:** shift elements `p..n-1` right from back to front, then write `x`. Spare space must exist; Java `int[]` arrays have fixed length, so if all `n` slots are occupied, you must allocate a new array or use a dynamic structure like `ArrayList`.

**Cost analysis:** finding `p` takes only `O(log(n+1))` comparisons, yet copying/shifting elements can take `Θ(n)` time. Creating a new array uses `Θ(n)` space for the result. Therefore **finding the insertion position quickly does not mean inserting into an array is always fast**.

## 8. Java 17+: complete program

The following file is named **`BoundsDemo.java`**, compiles with JDK 17+ without external libraries, and expects a nondecreasing sorted array. The example uses `Objects.requireNonNull` to reject `null` arrays, treating sortedness as a method **precondition** rather than scanning to check order on every query.

```java
import java.util.Arrays;
import java.util.Objects;

public class BoundsDemo {

    // First index i with a[i] >= x, or a.length.
    public static int lowerBound(int[] a, int x) {
        Objects.requireNonNull(a, "a");

        int lo = 0;
        int hi = a.length;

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

    // First index i with a[i] > x, or a.length.
    public static int upperBound(int[] a, int x) {
        Objects.requireNonNull(a, "a");

        int lo = 0;
        int hi = a.length;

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

    public static boolean contains(int[] a, int x) {
        int lower = lowerBound(a, x);
        return lower < a.length && a[lower] == x;
    }

    // Returns a NEW sorted array. The original input stays unchanged.
    public static int[] insertSorted(
            int[] a, int x, boolean afterEquals) {

        int position = afterEquals
                ? upperBound(a, x)
                : lowerBound(a, x);

        int[] result = new int[a.length + 1];

        System.arraycopy(a, 0, result, 0, position);
        result[position] = x;
        System.arraycopy(
                a, position,
                result, position + 1,
                a.length - position);

        return result;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 2, 2, 4, 7};
        System.out.println("Original: " + Arrays.toString(a));

        int[] queries = {0, 2, 3, 7, 8};
        for (int x : queries) {
            int lower = lowerBound(a, x);
            int upper = upperBound(a, x);
            int count = upper - lower;

            System.out.printf(
                    "x=%d: lower=%d, upper=%d, count=%d, found=%b%n",
                    x, lower, upper, count, contains(a, x));
        }

        System.out.println(
                "Insert 2 before equals at " + lowerBound(a, 2)
                + ": " + Arrays.toString(
                        insertSorted(a, 2, false)));

        System.out.println(
                "Insert 2 after equals at " + upperBound(a, 2)
                + ": " + Arrays.toString(
                        insertSorted(a, 2, true)));

        System.out.println(
                "Insert 3 at " + lowerBound(a, 3)
                + ": " + Arrays.toString(
                        insertSorted(a, 3, false)));

        int[] empty = {};
        System.out.printf(
                "Empty: lower=%d, upper=%d%n",
                lowerBound(empty, 5),
                upperBound(empty, 5));
    }
}
```

Compile and run from the directory containing `BoundsDemo.java`:

```bash
javac BoundsDemo.java
java BoundsDemo
```

**Exact standard output:**

```text
Original: [1, 2, 2, 2, 4, 7]
x=0: lower=0, upper=0, count=0, found=false
x=2: lower=1, upper=4, count=3, found=true
x=3: lower=4, upper=4, count=0, found=false
x=7: lower=5, upper=6, count=1, found=true
x=8: lower=6, upper=6, count=0, found=false
Insert 2 before equals at 1: [1, 2, 2, 2, 2, 4, 7]
Insert 2 after equals at 4: [1, 2, 2, 2, 2, 4, 7]
Insert 3 at 4: [1, 2, 2, 2, 3, 4, 7]
Empty: lower=0, upper=0
```

Notice that both lines inserting value 2 yield **the same array of values after insertion**, because duplicate integers carry no identity. The **position** printed shows the difference. For records such as `(id, score)`, that position decides whether the new record sits before or after existing records with the same score.

### Why does this code avoid common bugs?

- `lo` starts at 0 and `hi` starts at **`a.length`**, matching the half-open interval. Hence it returns `n` when inserting at the end.
- `mid = lo + (hi - lo) / 2` avoids adding two potentially large endpoints directly.
- `lowerBound` uses `a[mid] < x`; `upperBound` uses `a[mid] <= x`. The two conditions are never mixed.
- `contains` checks `lower < a.length` before accessing the array, preventing out-of-bounds errors when the key exceeds all elements.
- `insertSorted` copies exactly `position` prefix elements and `a.length-position` suffix elements; no duplicate element is lost.
- Using `System.arraycopy` shifts only storage slots without altering the relative order of existing elements.
- Empty arrays work naturally: `lower=upper=0`, and inserting at index 0 produces a single-element array.
- The code does not verify whether the array is actually sorted; that is required by the input contract. If a self-verifying API is needed, add an `O(n)` order check or design a class that continually enforces the sorted-array invariant.

## 9. Java `Arrays.binarySearch` and duplicate elements

The standard library provides `Arrays.binarySearch(int[] a, int key)` for ascending `int` arrays.

- **If key exists:** returns an index whose value equals the key, **with no guarantee of being first or last** in a duplicate group. Thus do not directly substitute a positive result for `lowerBound` or `upperBound`.
- **If key is absent:** returns negative `-(insertionPoint) - 1`, where `insertionPoint` is the index of the first element greater than the key, or `n` if none; since the key is absent, lower and upper coincide.
- To recover the insertion point on a negative return: `insertionPoint = -result - 1`.

Example `[1,2,2,2,4,7]` searching for key 3: the key is absent, insertion point is 4, so `Arrays.binarySearch(a,3)` returns `-5`. Searching for key 2, however, may return **any of indices 1, 2, or 3**; never write tests demanding a fixed index.

`Collections.binarySearch` likewise guarantees only finding an element equal to the key or an encoded insertion point, not the first/last duplicate. For lists with slow random access, actual search cost can differ from arrays; examine the concrete data structure.

When APIs return "an arbitrary matching result", if you require **first / last / count**, use the two boundary functions or an algorithm with that exact contract.

## 10. Duplicates by comparison key and multi-field records

For integers, "equal" usually means `==` by value. For objects, the duplicate criterion must be stated clearly:

- **Full-record duplicate**: all selected content fields are equal.
- **Search-key duplicate**: e.g., two invoices on the same date, two students with the same score, two orders with the same customer ID.
- **Comparator duplicate**: the comparator returns 0; that relation may **differ** from the object's `equals`.

Example:

```text
(An, score=70)
(Binh, score=80)
(Chi, score=80)
(Dung, score=90)
```

If the sequence is sorted by **ascending `score`**, querying `score=80` gives:

- `lowerBoundScore=1`.
- `upperBoundScore=3`.
- The tied-score group contains `Binh` and `Chi`, regardless of differing `id`s.

If you change the comparator to composite key `(ascending score, ascending id)`, two records with the same `score` but different `id` are no longer "equal under the full comparator". To retrieve **all records with the same score**, you cannot call both bounds with an object `(score=80,id=arbitrary)` and expect the slice to match the whole score group; you must search by **a predicate on the score field** or use appropriate boundary key pairs.

For strings, comparison must also stay consistent: case sensitivity, Unicode normalization, and locale rules can order visually similar values differently. For floating-point numbers, handle `NaN` explicitly and use a consistent comparison rule, such as `Double.compare` when appropriate to the contract; do not assume `<`, `<=` on `double` form a total order when `NaN` is present.

**Principle:** sorting, searching, and inserting must use the **exact same ordering relation**. If the relation changes, assumptions about boundary positions break.

## 11. When to use both bounds, and when to use other tools?

| Task | Solution | Time on sorted array |
| --- | --- | --- |
| Check if `x` exists | `lowerBound` and check element at `L` | `O(log(n+1))` |
| Find first record with key `>=x` | `lowerBound` | `O(log(n+1))` |
| Find first record with key `>x` | `upperBound` | `O(log(n+1))` |
| Count elements equal to `x` | `upperBound - lowerBound` | `O(log(n+1))` |
| Return all `k` elements equal to `x` | Find both bounds, then scan `[L,U)` | `O(log(n+1)+k)` |
| Insert into a sorted array | Find position `O(log(n+1))`, then shift/copy | `O(n)` total in general |
| Find key in an **unsorted** array | Linear scan, or sort first if many queries | Single scan `O(n)`; sorting has separate setup cost |

If querying an unsorted sequence only once, sorting the whole array in `O(n log n)` just to binary search can cost more than a linear scan `O(n)`. When there are very many queries on the same data, the initial sort cost can pay off.

If the application interleaves many **insertions** and **deletions**, maintaining a sorted array incurs frequent shifts. You may need a balanced tree or specialized index; the choice must consider **position/rank** query requirements, because many fast key-lookup structures **do not natively support** indexing by rank.

### Descending arrays

Both definitions above assume **nondecreasing ascending order**. For descending sequences, you cannot keep the `<`/`<=` conditions unchanged and expect correct answers. For example, to find the first position with `a[i] <= x` in a nonincreasing sequence, define the boundary of the appropriate predicate and flip comparisons accordingly. Always state the sort order clearly before writing code.

## 12. Boundary and property tests

Test special arrays as well, not only typical cases.

| Array | Key | Lower | Upper | Duplicate count | Note |
| --- | ---: | ---: | ---: | ---: | --- |
| `[]` | 5 | 0 | 0 | 0 | Empty array |
| `[2]` | 2 | 0 | 1 | 1 | Single element equal to key |
| `[2]` | 1 | 0 | 0 | 0 | Insert before |
| `[2]` | 3 | 1 | 1 | 0 | Insert after |
| `[2,2,2]` | 2 | 0 | 3 | 3 | All elements duplicate |
| `[2,2,2]` | 1 | 0 | 0 | 0 | Smaller than all |
| `[2,2,2]` | 3 | 3 | 3 | 0 | Larger than all |
| `[-5,-2,-2,0,8]` | -2 | 1 | 3 | 2 | Negative numbers and duplicates |
| `[1,2,2,2,4,7]` | 3 | 4 | 4 | 0 | Missing key in the middle |

Beyond the example table, you can run **property-based tests** across many generated sorted arrays:

1. Results always satisfy `0 <= lower <= upper <= n`.
2. For all `i < lower`: `a[i] < x`; for all `i >= lower`: `a[i] >= x`.
3. For all `i < upper`: `a[i] <= x`; for all `i >= upper`: `a[i] > x`.
4. All elements in `[lower,upper)` equal `x`; duplicate count must equal `upper-lower`.
5. The array after `insertSorted` has length `n+1`, remains sorted nondecreasingly, and contains every occurrence of old values plus one `x`; the source array is unchanged.
6. Missing-key cases must yield `lower==upper`. Present-key cases must yield `lower<upper`.

A cross-check approach on small arrays is **linear scanning** to find the first element `>=x` and first `>x`, then comparing against binary search. Linear scanning is slower on large arrays yet makes a great independent **oracle** in tests.

### Common mistakes

- Using `a[mid] == x` and returning immediately, yielding **an** arbitrary duplicate rather than first/last.
- Using `a[mid] < x` for both bounds, making `upper` wrong when multiple values equal `x`.
- Mixing half-open `[lo,hi)` with closed `[lo,hi]`, causing off-by-one bugs or reading `a[n]`.
- Setting `hi=mid-1` out of habit from another binary search version, even though the invariant requires retaining `mid` as a candidate.
- Forgetting that returning `n` is a **valid insertion position** but **not a valid element index**.
- Computing the last position as `upper-1` when the key is **absent**, mistakenly grabbing a smaller element.
- Finding the right boundary but inserting in place by shifting **left to right**, overwriting uncopied data; in-place right shifts must go from back to front.
- Using subtraction comparisons like `a[mid]-x` which can overflow `int` near extreme values; use relational operators or `Integer.compare`.
- Running binary search on unsorted data or using a comparator different from the sort comparator.
- Confusing the `O(log n)` position lookup speed with the `O(n)` array insertion speed.

## 13. Self-check exercises

**Exercise 1.** Given `a=[1,2,2,2,4,7]`. For keys `0,2,3,8`, write down `lower`, `upper`, occurrence count, and insertion position before/after the equal group.

**Exercise 2.** Given `a=[-3,-3,-1,0,0,5]`. Find the half-open interval containing all `0` values, the occurrence count, and the last position equal to `0`.

**Exercise 3.** A "binary search" function returns index 2 when searching for `2` in `[1,2,2,2,4,7]`. Is this wrong if the requirement is "any position"? Is it right if the requirement is "the first position"?

**Exercise 4.** Consider the record list `[(A,70),(B,80),(C,80),(D,90)]` sorted by score. Determine the insertion position for `(E,80)` so that (a) E stands before all 80-score records, (b) E stands after all 80-score records.

**Exercise 5.** Why can both `lower` and `upper` equal `n`? Is `a[lower] == x` valid then?

**Exercise 6.** If there are `k` duplicate elements, why can returning **all** `k` elements not take only `O(log n)` time in a model where every result must be enumerated?

**Exercise 7.** Write the invariant for lower bound using a half-open interval. Why must the `a[mid] >= x` branch set `hi=mid` instead of `hi=mid-1`?

### Suggested answers

1. For `0`: `L=U=0`, count 0, insert 0. For `2`: `L=1`, `U=4`, count 3, insert before at 1 or after at 4. For `3`: `L=U=4`, count 0, insert 4. For `8`: `L=U=6`, count 0, insert 6.
2. `L=3`, `U=5`, interval `[3,5)`, two 0s; last position equal to 0 is `4`.
3. Not wrong if any position equal to 2 is accepted; wrong if first occurrence is required, since the first index is `1`.
4. Insert before at index `1`; insert after at index `3`.
5. When no element satisfies `>=x` or `>x`, the functions return `n`. Never read `a[n]`; check `lower<n` first.
6. Outputting each element costs at least `\Omega(k)`, so the natural bound is `O(log(n+1)+k)`.
7. Indices smaller than `lo` are `<x`, indices from `hi` onward are `>=x`; when `a[mid]>=x`, `mid` itself may still be the lower bound, so we keep it in the candidate range via `hi=mid`.

## Key takeaways

For an array **sorted ascending**, **lower bound** is the first index with element `>=x`, and **upper bound** is the first index with element `>x`. Together they form `[L,U)` containing **exact all elements equal to the key**; the occurrence count is `U-L`. Insert before duplicates at `L`, and after duplicates at `U`. Both bounds can equal `n`, so distinguish **insertion positions** from **valid access indices**. Finding bounds via binary search takes `O(log(n+1))`, yet inserting into an array generally still takes `O(n)` due to shifting or copying elements.