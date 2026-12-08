# Searching in a Rotated Sorted Array and Applicable Assumptions

## 1. Problem and terminology

Suppose an array was **sorted in nondecreasing order**, then cut at some index and the two segments were swapped. For example:

~~~text
Sorted sequence:         [0, 1, 2, 4, 5, 6, 7]
Cut before value 4:      [0, 1, 2] | [4, 5, 6, 7]
Rotated sequence:        [4, 5, 6, 7, 0, 1, 2]
                                   ^ drop point
~~~

Problem: given a rotated array `a` and a search value `target`, find the index of an element equal to `target` without re-sorting the array. This is a binary search variant commonly known as **search in rotated sorted array**.

"Rotation" here means **circular shift of elements**, not reversing internal order: if the original sorted sequence is `s[0..n)`, we can write `a = s[k..n)` concatenated with `s[0..k)` for some valid index `k`. Rotating by 0 positions is also allowed. Saying the original sequence is **nondecreasing** permits equal elements; requiring all elements to be **distinct** is a stronger assumption that directly affects time complexity.

Valid examples when duplicates are permitted:

~~~text
[3, 3, 0, 0, 1, 1]  // rotated from [0, 0, 1, 1, 3, 3]
[1, 1, 1, 1]        // already nondecreasing under any rotation
[1, 2, 3, 4]        // unrotated (0-position rotation)
[]                  // empty input, no element found
~~~

Sequence `[2, 1, 3]` is **not** a rotation of a nondecreasing sequence: even though scanning left to right shows only one drop, no circular cut makes the entire sequence nondecreasing.

This lesson aims to determine **when halving is valid**, why the distinct-element version achieves O(log n), why duplicates can degrade it to O(n), and why input preconditions must be stated explicitly.

## 2. Input and output contract

We define a clear contract for the search function:

| Property | Convention |
| --- | --- |
| Input | Non-null integer array `a`, integer `target` |
| Precondition | `a` is a rotation of **one** nondecreasing array |
| Duplicates | Allowed, including wrapping across both ends after rotation |
| Output | **Any** index `i` satisfying `0 ≤ i < n` and `a[i] == target`; returns `−1` if absent |
| Empty array | Valid, result `−1` |
| Null array | Throws `NullPointerException` in the Java example |
| Side effects | Does not modify array contents or order |
| Complexity | O(log n) when elements are distinct; O(n) worst case when duplicates are allowed |
| Input stability | Array is not mutated concurrently during the search |

**Finding any position differs from finding the first position.** For instance, in `[3, 1, 1, 2, 3]`, `target = 3` has two valid answers: indices 0 and 4. This contract accepts either. If the **smallest index** is required, you must change the postcondition and adjust the algorithm or add an extra phase. In particular, equal elements can wrap across both ends after rotation, so standard ascending-array `lowerBound` cannot be applied blindly.

Returning `−1` is safe because **valid indices are always nonnegative**. Never use an element value as the "not found" sentinel: `target` could be `−1` or any other integer.

The search method at the end of this lesson **relies on the stated precondition**. It does not pre-scan the array to verify that it is truly a rotation; doing so would incur an O(n) pass even with distinct elements and lose the end-to-end O(log n) guarantee.

## 3. Why does binary search still work?

In a purely ascending array, comparing `target` with `a[mid]` discards one half because both sides are ordered. In a rotated array, the **entire** interval under consideration may not be ascending, yet with **distinct** elements, at least one of the two halves `[left, mid]` or `[mid, right]` remains sorted.

Example:

~~~text
[4, 5, 6, 7, 0, 1, 2]
 L        M        R

[left, mid] = [4, 5, 6, 7] is ascending
[mid, right] = [7, 0, 1, 2] is not ascending
~~~

If `target = 0`, it does not lie in the value interval `[4, 7]`, so we discard the left half and inspect the right half. As the interval shrinks, we keep checking which half is guaranteed ordered to decide.

With distinct elements, in an iteration where `a[mid]` does not yet equal `target`:

- If **`a[left] ≤ a[mid]`**, the left half `[left, mid]` is ascending. If **`a[left] ≤ target < a[mid]`**, `target` (if present) belongs to the left part, so set `right = mid − 1`. Otherwise set `left = mid + 1`.
- If **`a[left] > a[mid]`**, the right half `[mid, right]` is ascending. If **`a[mid] < target ≤ a[right]`**, set `left = mid + 1`. Otherwise set `right = mid − 1`.

The boundary inequalities are slightly asymmetric because **`a[mid] == target`** was checked first: in the left half, excluding `mid` uses `target < a[mid]`; in the right half, excluding `mid` uses `a[mid] < target`.

### Trace with distinct elements

Find `0` in `[4, 5, 6, 7, 0, 1, 2]`, 0-based indexing:

| Step | left | mid | right | a[mid] | Observation and update |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 3 | 6 | 7 | Left half `[4,5,6,7]` sorted, `0` not in `[4,7]`; `left=4` |
| 2 | 4 | 5 | 6 | 1 | Left half `[0,1]` sorted, `0` lies in `[0,1)`; `right=4` |
| 3 | 4 | 4 | 4 | 0 | Equals target; return index 4 |

Only three midpoint probes were needed. That is for this **specific dataset**, not a fixed step count for all `n`.

## 4. Pseudocode when all elements are distinct

~~~text
searchDistinct(a, target):
    left  = 0
    right = a.length - 1

    while left <= right:
        mid = left + (right - left) / 2

        if a[mid] == target:
            return mid

        if a[left] <= a[mid]:          // left half is sorted
            if a[left] <= target < a[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:                          // right half is sorted
            if a[mid] < target <= a[right]:
                left = mid + 1
            else:
                right = mid - 1

    return -1
~~~

The formula `mid = left + (right − left) / 2` avoids integer overflow compared to `(left + right) / 2` on large indices. In Java this performs integer division when `left` and `right` are integers; `left ≤ right` ensures the difference is nonnegative.

Remember: comparing `a[mid]` directly with `target` and shifting `left`/`right` **as on a plain sorted array** is wrong, because a rotated array has a segment of larger values followed by smaller values.

## 5. How do duplicate elements destroy information?

When repeated values are allowed, boundary comparisons may **fail to reveal which half is sorted**. Look at:

~~~text
a = [1, 1, 1, 1, 0, 1]
     L     M     R
target = 0

a[left] = a[mid] = a[right] = 1
~~~

All three boundary values are equal, yet a different value (`0`) can still sit inside the interval. Looking only at `a[left]`, `a[mid]`, and `a[right]` is not enough to tell whether the rotation drop lies on the left or right. Assuming one half is strictly sorted and discarding a half without proof risks dropping `target`.

Since we already verified `a[mid] != target`, when **`a[left] == a[mid] == a[right]`** we know for sure that `a[left]` and `a[right]` are both **not** equal to `target`. Hence we can safely discard **those two endpoints**:

~~~text
if a[left] == a[mid] && a[mid] == a[right]:
    left = left + 1
    right = right - 1
    continue
~~~

This rule is always safe: if `target` exists, it does not sit at either discarded endpoint. After shrinking, we continue applying halving to the remaining interval.

Discard both endpoints only after confirming `mid` is not `target` and all three values match. Never arbitrarily discard a large chunk just because "many elements look the same".

### Trace of the ambiguous case

With `a = [1, 1, 1, 1, 0, 1]`, `target = 0`:

| Step | [left, right] | mid, a[mid] | Decision |
| ---: | --- | --- | --- |
| 1 | [0, 5] | 2, 1 | `a[left] = a[mid] = a[right] = 1 != target`; trim endpoints → [1, 4] |
| 2 | [1, 4] | 2, 1 | Left half `[1,1]` sorted, target not there; leaves `[3,4]` |
| 3 | [3, 4] | 3, 1 | Left half has only `1`, target not there; leaves `[4,4]` |
| 4 | [4, 4] | 4, 0 | Found, return 4 |

Trimming one endpoint pair at a time can drag on. For example, `[1,1,1,1,1,1]` searching for `target = 2`: many iterations remove at most 2 elements, yielding a step count proportional to `n`. Thus **with duplicates, the worst-case time is O(n)**, even though many duplicate inputs still finish quickly.

## 6. General pseudocode allowing duplicates

~~~text
searchRotated(a, target):
    left  = 0
    right = a.length - 1

    while left <= right:
        mid = left + (right - left) / 2

        if a[mid] == target:
            return mid

        if a[left] == a[mid] && a[mid] == a[right]:
            left  = left + 1
            right = right - 1
            continue

        if a[left] <= a[mid]:
            if a[left] <= target < a[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:
            if a[mid] < target <= a[right]:
                left = mid + 1
            else:
                right = mid - 1

    return -1
~~~

This is a unified implementation working both when elements are distinct and when duplicates occur, under the precondition that the sequence is a rotation of a nondecreasing sequence. The duplicate branch runs **after** checking equality with `target`, so it never accidentally discards an answer at `mid`.

Finding the "rotation point" first is not mandatory. If you split the problem into finding the pivot and then binary searching the appropriate half, you still must handle the ambiguity of duplicates when locating the pivot. A pivot-finding algorithm that assumes distinct values can fail on inputs allowing duplicates.

## 7. Invariant and correctness proof

The proof should separate "never dropping an answer" from "the loop terminates".

### 7.1. Search-interval invariant

At the start of every iteration, if `target` exists anywhere in the array and has not yet been returned, then **an index containing `target` exists within `[left, right]`**. Positions discarded in earlier iterations do not contain the only remaining solution the algorithm needs.

Base case: initially `[left, right] = [0, n−1]`, covering all indices. When `n=0`, `left=0, right=−1` and the loop does not execute, which is right since no elements exist.

Maintenance step:

1. If `a[mid]` equals `target`, return a valid index immediately.
2. If `a[left] = a[mid] = a[right]` yet differs from `target`, neither endpoint holds `target`, so shrinking to `[left+1, right−1]` preserves all possible answers.
3. In the remaining branches, the property "the array is a rotation of a nondecreasing sequence" plus endpoint comparisons identify the half proven to be ordered. If `target` falls within that half's value range, only that half can contain `target`; otherwise, discarding that half and continuing in the other half preserves the answer. This holds for arrays with duplicates as well once the ambiguous equal-triple case has been excluded.

Because every elimination discards only positions guaranteed unnecessary, the invariant remains true. If the loop exits without finding `target`, `left > right` and the interval is empty. The invariant then implies `target` is absent from the array, so returning `−1` is correct.

### 7.2. The loop always terminates

Whenever a result is not yet returned, every branch **strictly reduces** the number of indices in `[left, right]`:

- `left = mid + 1` discards at least one position;
- `right = mid − 1` discards at least one position;
- `left++` and `right--` discard at least one endpoint, possibly both.

Since the remaining index count is finite and cannot turn negative, the loop terminates. Combined with the invariant, this proves the function meets its postcondition on every input satisfying the precondition.

**Note on preconditions:** if `a` is not a rotation of a nondecreasing sequence, the reasoning "one part is ordered so the other can be dropped" no longer holds. The program may still run and return an accidentally right index or `−1`, yet **has no guarantee of finding every present element**. That is why validating inputs and executing the search are two separate responsibilities.

## 8. Complexity: conditional O(log n)

Let `n` be the array length, assuming element access and integer comparison take O(1).

| Scenario | Best case | Worst case | Auxiliary space |
| --- | --- | --- | --- |
| Valid rotated array, **all distinct values** | Θ(1) if hit right at `mid` | Θ(log n) for sufficiently large `n` | Θ(1) |
| Valid rotated array, **duplicates allowed** | Θ(1) | O(n), with concrete Θ(n) families | Θ(1) |
| Scan to verify input then search | No longer just search cost | O(n) even for distinct elements | Θ(1) if checked directly with a counter |

With distinct values, each iteration eliminates about half the elements, so iterations scale as log₂ n. With duplicates, the `a[left] = a[mid] = a[right]` branch may shrink the interval by only 2, giving a recurrence near T(n) = T(n−2) + O(1), i.e., Θ(n) in the worst case. Thus claiming "searching any rotated array is O(log n) even with duplicates" is **false** for this algorithm.

Even with O(n) worst-case time under duplicates, auxiliary space remains Θ(1): only `left`, `right`, `mid`, and a few scalars are used, with no auxiliary arrays allocated. Actual wall-clock time also depends on size, data distribution, CPU, cache, JVM, and comparison counts. Big-O measures growth bounds under a cost model, not milliseconds of a single run.

### When must you change approaches?

If worst-case O(log n) is strictly mandatory, you need a stronger assumption or data structure, such as **distinct values**, reliable pre-stored pivot metadata, or an index maintained outside the array. For an arbitrary rotated array with many duplicates accessed solely by value comparisons, ambiguous cases can force linear inspection.

With many queries on the same data, consider preprocessing and indexing costs. With a single query or a short sequence, an O(n) linear scan is sometimes simpler and more appropriate. The choice depends on correctness requirements, real data, and total workflow cost.

## 9. Checking whether an array is truly a "rotated sorted array"

There are two different situations:

1. **The contract guarantees valid input:** the search method can run directly, keeping the O(log n) bound when values are distinct.
2. **Untrusted input:** you can actively verify the structure before searching, though an O(n) cost must be added.

A helpful property of a rotated nondecreasing array is: traversing **circularly** from `a[0]` to `a[n−1]` and back to `a[0]`, the number of adjacent pairs with a **strict decrease** `a[i] > a[(i+1) mod n]` is at most 1. For nonempty arrays, that condition is also sufficient for there to exist a starting position whose circular read is nondecreasing. If there are zero strict decreases around the circle, all elements are equal.

Examples:

~~~text
a = [4, 5, 6, 7, 0, 1, 2]
Exactly one decrease 7 -> 0: valid.

a = [3, 3, 0, 0, 1, 1]
Exactly one decrease 3 -> 0: valid.

a = [2, 1, 3]
Two circular decreases: 2 -> 1 and 3 -> 2: invalid.
~~~

Counting decreases solely across the **n−1 linear adjacent pairs** is not enough: `[2,1,3]` has only one internal decrease yet is not a rotation of a nondecreasing sequence. You must include the wrap-around pair **last → first**. Empty or single-element sequences are valid by contract convention.

The check takes O(n) time and O(1) auxiliary space. Use it only when data validation is actually required; running it inside every search call makes total cost O(n) even for distinct arrays.

## 10. Full standalone Java 17+ implementation

The example below separates two methods:

- `search`: finds **one** index matching `target` or `−1`, assuming a valid nondecreasing rotated array; supports duplicates.
- `isRotationOfNondecreasing`: checks the rotation structure when needed, taking O(n). Not called automatically inside `search`.

Save the program as **`RotatedSortedSearch.java`**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class RotatedSortedSearch {
    private RotatedSortedSearch() {}

    /**
     * Precondition: a is a rotation of a nondecreasing int array.
     * Returns any matching index, or -1 when target is absent.
     * Does not modify a. Null input throws NullPointerException.
     *
     * O(log n) worst-case for distinct elements.
     * O(n) worst-case when duplicate elements are allowed.
     * O(1) extra space.
     */
    public static int search(int[] a, int target) {
        Objects.requireNonNull(a, "a");

        int left = 0;
        int right = a.length - 1;

        while (left <= right) {
            int mid = left + (right - left) / 2;

            if (a[mid] == target) {
                return mid;
            }

            // Equal boundaries cannot identify the sorted half.
            if (a[left] == a[mid] && a[mid] == a[right]) {
                left++;
                right--;
                continue;
            }

            if (a[left] <= a[mid]) { // Left half is sorted.
                if (a[left] <= target && target < a[mid]) {
                    right = mid - 1;
                } else {
                    left = mid + 1;
                }
            } else { // Right half is sorted.
                if (a[mid] < target && target <= a[right]) {
                    left = mid + 1;
                } else {
                    right = mid - 1;
                }
            }
        }

        return -1;
    }

    /**
     * Checks whether a is a rotation of a nondecreasing array.
     * An empty array is considered valid.
     * O(n) time, O(1) extra space.
     */
    public static boolean isRotationOfNondecreasing(int[] a) {
        Objects.requireNonNull(a, "a");
        int n = a.length;
        if (n < 2) {
            return true;
        }

        int decreases = 0;
        for (int i = 0; i < n; i++) {
            int next = (i + 1) % n;
            if (a[i] > a[next]) {
                decreases++;
                if (decreases > 1) {
                    return false;
                }
            }
        }
        return true;
    }

    private static void show(String label, int[] a, int target) {
        System.out.println(label + ": " + Arrays.toString(a)
                + ", target=" + target
                + ", index=" + search(a, target));
    }

    public static void main(String[] args) {
        show("Distinct", new int[] {4, 5, 6, 7, 0, 1, 2}, 0);
        show("Duplicates", new int[] {1, 1, 1, 1, 0, 1}, 0);
        show("Wrapped", new int[] {3, 1, 1, 2, 3}, 3);
        show("Missing", new int[] {2, 2, 2, 2}, 3);
        show("Empty", new int[] {}, 9);
        show("Unrotated", new int[] {1, 2, 3, 4}, 3);
        show("Negative", new int[] {-1, 0, 2, -5, -3}, -5);

        System.out.println("Valid [2, 1, 3]: "
                + isRotationOfNondecreasing(new int[] {2, 1, 3}));

        try {
            search(null, 1);
        } catch (NullPointerException ex) {
            System.out.println("Null: NullPointerException");
        }
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac RotatedSortedSearch.java
java RotatedSortedSearch
~~~

Exact expected stdout:

~~~text
Distinct: [4, 5, 6, 7, 0, 1, 2], target=0, index=4
Duplicates: [1, 1, 1, 1, 0, 1], target=0, index=4
Wrapped: [3, 1, 1, 2, 3], target=3, index=4
Missing: [2, 2, 2, 2], target=3, index=-1
Empty: [], target=9, index=-1
Unrotated: [1, 2, 3, 4], target=3, index=2
Negative: [-1, 0, 2, -5, -3], target=-5, index=3
Valid [2, 1, 3]: false
Null: NullPointerException
~~~

In the Wrapped example, `a[0]` and `a[4]` both equal 3, yet the algorithm returns **4**. That is valid because the contract asks only for **any** valid index, not the first index. Changing tie handling in another implementation could also return 0.

**Implementation note:** `long` or explicit checks may be needed if a problem operates on indices or arithmetic outside `int` range; here computing `mid` is safe via `left + (right−left)/2`. Direct comparisons between `a[i]` and `target` avoid subtracting two `int` values, preventing subtraction overflow.

## 11. Contract-based testing

Testing only a single rotated array without duplicates is insufficient. Include at least these categories:

| Array `a` | `target` | Valid result | What it tests |
| --- | ---: | --- | --- |
| [] | 9 | −1 | Empty array |
| [7] | 7 | 0 | Single element, found |
| [7] | 8 | −1 | Single element, absent |
| [1, 2, 3, 4] | 3 | 2 | Unrotated |
| [4, 5, 6, 7, 0, 1, 2] | 0 | 4 | Rotated, distinct |
| [4, 5, 6, 7, 0, 1, 2] | 3 | −1 | Missing in rotated array |
| [1, 1, 1, 1, 0, 1] | 0 | 4 | Three equal bounds, must shrink |
| [3, 1, 1, 2, 3] | 3 | 0 or 4 | Multiple matches, first not required |
| [2, 2, 2, 2] | 3 | −1 | All equal, not found |
| [2, 2, 2, 2] | 2 | Any index from 0 to 3 | All equal, found |
| [-1, 0, 2, -5, -3] | -5 | 3 | Negative numbers and rotation |
| [Integer.MIN_VALUE, Integer.MAX_VALUE] | Integer.MAX_VALUE | 1 | `int` extremes |
| null | 1 | NullPointerException | Invalid input |

For general testing, generate many **nondecreasing sorted arrays**, pick random cut points `k`, and rotate them to produce valid arrays. For each `target`, use a linear scan as an **oracle**:

~~~text
expectedExists = does there exist i with a[i] == target?
result = search(a, target)

If expectedExists:
    check 0 <= result < a.length
    check a[result] == target
Else:
    check result == -1
~~~

Do not require `result` to equal the exact index found by the oracle when duplicates exist, since both algorithms may legitimately return different matching indices.

Also test **rotation invariance**: for the same multiset of elements, rotating at different cut points does not alter the existence of `target`, even though the returned index can change. Before and after the call, array contents must remain identical.

When testing `isRotationOfNondecreasing` separately, include:

- Plain ascending sequence → true.
- Properly rotated ascending sequence → true.
- All-equal sequence → true.
- `[2, 1, 3]` → false (two circular decreases).
- `[]` and `[5]` → true by contract.

This kind of **property-based testing** is more informative than a one-off timing run: first prove the function returns right results across valid inputs, and only then compare speed against linear scan or other search strategies.

## 12. Common mistakes

1. **Forgetting the rotated sorted precondition.** You cannot apply this algorithm blindly to arbitrary sequences. If input validity is uncertain, validate or pick another method.
2. **Using standard binary search on a rotated array.** Not every element left of `mid` is smaller than `mid`; standard half-elimination fails.
3. **Claiming O(log n) even with duplicates.** Three equal boundaries can force endpoint-by-endpoint shrinking, making the worst case O(n).
4. **Discarding half the array when the sorted half cannot be determined.** When `a[left] == a[mid] == a[right]` and differs from `target`, you can only safely drop the checked endpoints; never guess which side holds the pivot.
5. **Getting `<` and `≤` signs wrong.** After checking `a[mid] == target`, half-retention conditions take the form `a[left] ≤ target < a[mid]` or `a[mid] < target ≤ a[right]`.
6. **Using `(left + right) / 2` with large indices.** Adding two `int` indices can overflow; use `left + (right−left)/2`.
7. **Confusing any position with the first position.** Rotated arrays with duplicates can place the same value at both ends.
8. **Finding the pivot assuming distinct values and applying it to duplicates.** Halving rules when many values match must be re-analyzed.
9. **Checking validity only via drops across linear adjacent pairs.** You must include the wrap-around pair from last to first element; `[2,1,3]` is the counterexample.
10. **Ignoring verification or preprocessing costs.** If scanning the array in O(n) before every query, the overall pipeline is no longer O(log n).
11. **Reordering elements for easier lookup yet returning new indices.** Sorting alters indices; if original array indices are required, keep an index mapping.
12. **Failing to test empty, single-element, all-duplicate, and absent-target cases.** Those cases quickly expose stopping-condition or boundary bugs.

## 13. When should this be applied?

This algorithm fits when data is **a rotation of a nondecreasing sequence**, you need to find a value in the array, and you want to avoid re-sorting in order to preserve existing indices. If all elements are distinct, it achieves O(log n) time and O(1) auxiliary space. If duplicates exist, it remains correct provided you accept O(n) worst-case time.

Before using it in a real system, confirm:

- [ ] The sequence is truly a rotation of **a nondecreasing sequence**, not an arbitrary array with one drop.
- [ ] Are duplicates allowed, and is worst-case O(log n) strictly required?
- [ ] Does the output require any index, the first, the last, or all positions?
- [ ] Are empty arrays, null inputs, and absent targets handled per contract?
- [ ] Do value comparisons and range boundaries use `<` and `≤` properly?
- [ ] Have verification, preprocessing, or index-building costs been counted if applicable?
- [ ] Do tests verify target existence rather than demanding one fixed index when duplicates appear?
- [ ] Does the array remain unmodified during and after the call?

**Closing principle:** on a rotated ordered sequence, we can still binary search by identifying one half that remains sorted. When matching boundary values obscure that information, trimming endpoints safely is necessary; in exchange, worst-case time becomes linear. Every claim about correctness and speed must stay tied to the stated **input assumptions**.