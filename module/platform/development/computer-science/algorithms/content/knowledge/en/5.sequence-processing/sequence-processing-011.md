# Array Partitioning and In-Place Grouping

**Array partitioning** rearranges elements so they lie in **contiguous regions** satisfying a criterion—for example, even numbers before odd numbers, numbers smaller than a pivot before numbers greater than or equal to the pivot, or splitting data into three groups: less than, equal to, and greater than a pivot. Partitioning is often a subroutine inside larger algorithms such as quicksort, quickselect, and data filtering tasks.

**In-place** means the algorithm operates directly on the input array and requires only **O(1) auxiliary space** in the examples of this lesson. Swapping elements can change their original relative order; therefore, **grouping** requirements must be distinguished from **stable grouping** requirements.

## 1. Precise Specification of Partitioning

Given an array `A` of length `n` and a boolean predicate `P(x)`, the **two-way partitioning** problem asks for a boundary `k` such that:

- Every element in index range **`[0, k)`** satisfies `P`.
- Every element in **`[k, n)`** does not satisfy `P`.
- The result contains **the exact original elements, including duplicate counts**; the algorithm may only permute positions.
- If required to be in-place, rearrangements happen directly inside `A`, without allocating an auxiliary array whose size grows with `n`.

The half-open interval **`[a, b)`** covers indices `a, a + 1, ..., b - 1`, excluding `b`. With this notation, `k` is both the starting index of the second group and the **number of elements in the first group**.

For example, partitioning by `P(x) = "x is even"` on `A = [4, 5, 2, 1, 6, 3]` can produce `[4, 2, 6, 1, 5, 3]` with `k = 3`. This output is valid because the first three values are even and the last three are odd. **Partitioning does not require each group to be sorted in ascending order.**

Two different output arrays can both satisfy the specification. If the problem also requires **preserving the relative order of elements within each group**, stability must be stated explicitly.

## 2. Two-Pointer Technique

One in-place partitioning approach maintains two pointers `left` and `right` bounding the **unclassified segment**. During execution, the array is divided into three regions:

| Region | Meaning |
| --- | --- |
| `A[0 .. left-1]` | Confirmed in first group, satisfies `P`. |
| `A[left .. right]` | Unclassified, still to be processed. |
| `A[right+1 .. n-1]` | Confirmed in second group, does not satisfy `P`. |

Empty regions are valid. Initially `left = 0`, `right = n - 1`: the entire array is unclassified.

Processing rules:

1. If `A[left]` satisfies `P`, keep it on the left side and increment `left`.
2. If `A[left]` does not satisfy `P`, swap `A[left]` with `A[right]`, then decrement `right`. The non-matching element has been placed into the right region.
3. **Do not increment `left` in step 2**, because the element just moved from `right` to `left` has not been inspected yet.
4. Stop when `left > right`; return `left` as the boundary.

Pseudocode:

```text
ALGORITHM PARTITION(A, P)
    left <- 0
    right <- LENGTH(A) - 1

    WHILE left <= right DO
        IF P(A[left]) THEN
            left <- left + 1
        ELSE
            SWAP(A[left], A[right])
            right <- right - 1
        END IF
    END WHILE

    RETURN left
END ALGORITHM
```

`P` in the pseudocode represents a deterministic predicate per element, not mandatory Java syntax. The condition `left <= right` ensures the final element is processed when the two pointers meet, including when either group ends up empty.

### Simulation with Even and Odd Numbers

Take `A = [4, 2, 5, 1, 6, 3]`, where `P(x)` is "`x` is even":

| State | `left` | `right` | Action |
| --- | ---: | ---: | --- |
| `[4, 2, 5, 1, 6, 3]` | 0 | 5 | `4` even: increment `left` to `1`. |
| `[4, 2, 5, 1, 6, 3]` | 1 | 5 | `2` even: increment `left` to `2`. |
| `[4, 2, 5, 1, 6, 3]` | 2 | 5 | `5` odd: swap `5` with `3`, decrement `right` to `4`. |
| `[4, 2, 3, 1, 6, 5]` | 2 | 4 | `3` odd: swap `3` with `6`, decrement `right` to `3`. |
| `[4, 2, 6, 1, 3, 5]` | 2 | 3 | `6` even: increment `left` to `3`. |
| `[4, 2, 6, 1, 3, 5]` | 3 | 3 | `1` odd: swap index `3` with itself, decrement `right` to `2`. |

Now `left = 3 > right = 2`, returning `k = 3`. The array after processing is **`[4, 2, 6, 1, 3, 5]`**. Swapping an element with itself causes no harm; you can optimize to skip self-swaps, though it is unnecessary for correctness.

## 3. Why Are Two Pointers Correct and Guaranteed to Terminate?

A partitioning algorithm must guarantee two independent properties: **never misclassifying elements** and **never looping infinitely**.

**Loop invariant:** before each iteration, all elements in `[0, left)` satisfy `P`, all elements in `(right, n)` do not satisfy `P`, and `[left, right]` is unexamined.

- **Initialization:** both classified regions are empty, so the invariant holds.
- **Maintenance:** if `P(A[left])` is true, move that element into the left region by incrementing `left`. If false, swap it to `right`; after decrementing `right`, the expanded right region holds an element failing `P`. The value moved into `left` remains in the unclassified region and will be checked next.
- **Termination:** when `left > right`, the unclassified region is empty. The remaining two regions form the exact specified partition with boundary `k = left`.

`SWAP` only exchanges two elements, so it **never loses, adds, or duplicates values**. That is why the output preserves the exact multiset of the input.

Let the number of unclassified elements be `U = max(0, right - left + 1)`. Each iteration either increments `left` by `1` or decrements `right` by `1`, so while elements remain, `U` decreases by `1`. Since `U` is a non-negative integer, the loop must stop. For an array of length `n`, the loop executes at most `n` iterations: **O(n) time**, **O(1) auxiliary space**. Swapping elements needs only a single temporary variable.

## 4. Java 17+ Implementation: Two-Way and Three-Way Partitioning

Create the file **`InPlacePartitionDemo.java`**. The program provides two algorithms: placing even numbers before odd numbers, and splitting into three groups relative to a pivot.

```java
import java.util.Arrays;

public class InPlacePartitionDemo {
    public static int evenFirst(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("a must not be null");
        }

        int left = 0;
        int right = a.length - 1;

        while (left <= right) {
            if ((a[left] & 1) == 0) {
                left++;
            } else {
                swap(a, left, right);
                right--;
            }
        }

        return left;
    }

    public static int[] threeWay(int[] a, int pivot) {
        if (a == null) {
            throw new IllegalArgumentException("a must not be null");
        }

        int lt = 0;
        int i = 0;
        int gt = a.length - 1;

        while (i <= gt) {
            if (a[i] < pivot) {
                swap(a, lt, i);
                lt++;
                i++;
            } else if (a[i] > pivot) {
                swap(a, i, gt);
                gt--;
            } else {
                i++;
            }
        }

        return new int[] {lt, gt + 1};
    }

    private static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    public static void main(String[] args) {
        int[] a = {4, 2, 5, 1, 6, 3};
        int k = evenFirst(a);
        System.out.println("evenSplit=" + k);
        System.out.println("evenGrouped=" + Arrays.toString(a));

        int[] b = {4, 2, 5, 2, 7, 2, 1};
        int[] bounds = threeWay(b, 2);
        System.out.println("threeWayBounds=" + Arrays.toString(bounds));
        System.out.println("threeWayGrouped=" + Arrays.toString(b));

        int[] c = {-3, -2, 0, 7, 4};
        int negativeSplit = evenFirst(c);
        System.out.println("negativeSplit=" + negativeSplit);
        System.out.println("negativeGrouped=" + Arrays.toString(c));
    }
}
```

Compile and run in the directory containing the file:

```bash
javac InPlacePartitionDemo.java
java InPlacePartitionDemo
```

Deterministic output of the program:

```text
evenSplit=3
evenGrouped=[4, 2, 6, 1, 3, 5]
threeWayBounds=[1, 4]
threeWayGrouped=[1, 2, 2, 2, 7, 5, 4]
negativeSplit=3
negativeGrouped=[4, -2, 0, 7, -3]
```

**Note on negative numbers:** the condition `(a[left] & 1) == 0` checks the lowest bit to distinguish even/odd for negative numbers and zero in Java's integer representation. Using `x % 2 == 0` also checks evenness accurately; however, checking oddness with `x % 2 == 1` is **wrong for negative odd numbers** in Java, because `-3 % 2 == -1`.

**Note on boundaries:** `evenFirst` returns the start index of the odd group, which is also the count of even numbers. `threeWay` returns a two-element array `{lt, gt + 1}` marking the two boundaries between the three regions. The boundary array has fixed length `2`, so auxiliary space remains O(1).

The program mutates the passed array directly. The caller observes the swapped elements, even while the boundary index is returned separately.

## 5. Three-Way Partitioning (Dutch National Flag)

When data must be split into **three groups**—less than, equal to, and greater than a pivot—a three-way algorithm is typically more effective than partitioning into two groups and then isolating elements equal to the pivot. This technique is also known as the **Dutch National Flag** algorithm.

Given `pivot`, the output specification consists of three contiguous segments:

- `A[0 .. lt-1]`: all values **`< pivot`**.
- `A[lt .. gt]`: all values **`== pivot`**.
- `A[gt+1 .. n-1]`: all values **`> pivot`**.

During execution, three indices `lt`, `i`, `gt` maintain four regions:

| Active region | Invariant |
| --- | --- |
| `[0, lt)` | Classified: less than pivot. |
| `[lt, i)` | Classified: equal to pivot. |
| `[i, gt]` | Unclassified. |
| `(gt, n)` | Classified: greater than pivot. |

Pseudocode:

```text
ALGORITHM THREE_WAY_PARTITION(A, pivot)
    lt <- 0
    i <- 0
    gt <- LENGTH(A) - 1

    WHILE i <= gt DO
        IF A[i] < pivot THEN
            SWAP(A[lt], A[i])
            lt <- lt + 1
            i <- i + 1
        ELSE IF A[i] > pivot THEN
            SWAP(A[i], A[gt])
            gt <- gt - 1
        ELSE
            i <- i + 1
        END IF
    END WHILE

    RETURN (lt, gt + 1)
END ALGORITHM
```

**Why is `i` not incremented in the greater-than-pivot branch?** The element swapped from `A[gt]` into `A[i]` has not been examined yet. Incrementing `i` right away could skip an unclassified element. Conversely, in the less-than-pivot branch, the value swapped from `A[lt]` (when `lt < i`) belongs to the equal-to-pivot group, so incrementing both `lt` and `i` preserves both classified regions.

With `A = [4, 2, 5, 2, 7, 2, 1]` and `pivot = 2`, the array transforms as:

```text
Initial:       [4, 2, 5, 2, 7, 2, 1]
4 > 2:         [1, 2, 5, 2, 7, 2, 4]
1 < 2:         [1, 2, 5, 2, 7, 2, 4]
2 = 2:         [1, 2, 5, 2, 7, 2, 4]
5 > 2:         [1, 2, 2, 2, 7, 5, 4]
2 = 2:         [1, 2, 2, 2, 7, 5, 4]
2 = 2:         [1, 2, 2, 2, 7, 5, 4]
7 > 2:         [1, 2, 2, 2, 7, 5, 4]
Result:        [1, 2, 2, 2, 7, 5, 4]
Bounds:        [1, 4]
```

The returned bounds are **`[1, 4]`**; the segments are `[0, 1)` less than `2`, `[1, 4)` equal to `2`, and `[4, 7)` greater than `2`. Any group can be empty; for example, if no element equals the pivot, both bounds are equal.

**Termination proof:** the number of unclassified elements is `gt - i + 1` while `i ≤ gt`. Each iteration either increments `i` or decrements `gt`, reducing the unclassified region's length by `1`. Thus worst-case time is **O(n)** assuming constant-time comparisons and swaps, with **O(1)** auxiliary space.

Three-way partitioning **does not sort** elements within each group in ascending order. It is useful when data contains many values equal to the pivot, such as the partitioning step of three-way quicksort, but a partitioned array must not be mistaken for a sorted array.

## 6. In-Place and Stable Are Two Different Requirements

**Stable partitioning** preserves the original relative order of elements within **each group**.

For example, grouping even before odd on `[5, 2, 3, 4, 1]`:

- In the input, the even group appears in order `[2, 4]` and the odd group in order `[5, 3, 1]`.
- A stable output must preserve those exact orders, yielding **`[2, 4, 5, 3, 1]`**.
- The two-ended swapping technique in Section 2 **does not guarantee** preserving order inside each group, even though it partitions accurately.

A simple stable partition scans the array, writing matching elements into an auxiliary array first and non-matching elements afterward. This easily achieves **O(n)** time, yet uses **O(n)** auxiliary space, so it is not in-place in the O(1) auxiliary space sense.

A simple **both stable and in-place** partition also exists, though typically trading off time. For instance, scan left to right; upon encountering an even element, **shift the entire seen block of odd elements right** by one slot to insert the even element at the boundary. Pseudocode:

```text
ALGORITHM STABLE_EVEN_FIRST_IN_PLACE(A)
    boundary <- 0

    FOR i FROM 0 TO LENGTH(A) - 1 DO
        IF IS_EVEN(A[i]) THEN
            chosen <- A[i]
            j <- i

            WHILE j > boundary DO
                A[j] <- A[j - 1]
                j <- j - 1
            END WHILE

            A[boundary] <- chosen
            boundary <- boundary + 1
        END IF
    END FOR

    RETURN boundary
END ALGORITHM
```

Shifting only affects the already-scanned segment, so odd elements keep their order while even elements are inserted in order of appearance. The algorithm uses **O(1)** auxiliary space, yet if many even elements must cross many odd elements, total shifts can reach **O(n²)**.

Do not conclude that in-place stable partitioning always forces O(n²): more sophisticated algorithms exist. The point to remember is that **stability cannot be assumed by default for an O(n) two-ended swap algorithm**; any stability requirement must be handled explicitly when choosing or designing an algorithm.

## 7. Edge Cases to Test

| Case | Expected even–odd partition | Boundary `k` |
| --- | --- | ---: |
| `[]` | Array remains empty. | 0 |
| `[2, 4]` | All elements in even group. | 2 |
| `[1, 3]` | All elements in odd group (order may change). | 0 |
| `[0]` | `0` is even. | 1 |
| `[-3, -2, 0, 7, 4]` | Three evens `-2, 0, 4` placed at the front. | 3 |
| `[5]` | One odd number; even group is empty. | 0 |

For three-way partitioning, test at least: empty array, all elements `< pivot`, all elements `== pivot`, all elements `> pivot`, duplicate values, and pivot absent from the array. Returned boundaries must stay consistent even when one or two groups are empty.

If one algorithm uses an **inclusive** end index while another uses an **exclusive** upper bound, careless conversion easily causes off-by-one errors. In this lesson, output intervals all use `[start, end)` to reduce confusion.

## 8. When to Apply Which Approach?

| Problem | Approach | Pros and limitations |
| --- | --- | --- |
| Split into two groups by `P(x)` without needing to keep order | Two pointers over unclassified segment | O(n) time, O(1) auxiliary space. |
| Split into three groups `<, =, >` around pivot | Three-way Dutch National Flag | Single pass, O(n), O(1), efficient with many duplicates of pivot. |
| Must preserve order within each group and auxiliary space is allowed | Two-pass scan into buffer array | Simple, O(n) time, O(n) auxiliary space. |
| Must preserve order with O(1) auxiliary space | Insert at boundary via shifting | Easy to understand, O(1) space, but can take O(n²) time. |
| Need entire array sorted ascending | Appropriate sorting algorithm | Partitioning is only an intermediate step, not full sorting. |
| Need the `k`-th order statistic | Selection algorithm using partitioning | Partitioning narrows the search range; analyze pivot selection and worst case. |

For problems with more than three categories, you can count group sizes first and place segments, or use other distribution algorithms. When the number of groups varies with the input, **memory for counters/boundaries** must be counted in space complexity, not claimed as O(1).

## 9. Common Mistakes and Self-Checks

1. **Advancing both pointers after every swap:** the newly moved element has not been inspected and may be skipped. Maintain the exact bounds of the unclassified region.
2. **Confusing `left < right` and `left <= right`:** if using a different condition, verify the last element when pointers meet still gets classified.
3. **Swapping while losing data:** use a temporary variable or proper swap; do not overwrite one element before saving its old value.
4. **Misclassifying negative numbers:** in Java, `x % 2 == 1` fails to recognize `-3` as odd; use `(x & 1) != 0` or `x % 2 != 0`.
5. **Incrementing `i` after swapping a `> pivot` value with `A[gt]` in three-way partition:** the new value at `i` is unclassified and could be skipped.
6. **Confusing partitioned output with sorted output:** satisfying group predicates does not order values inside each group.
7. **Forgetting stability:** an output matching group criteria can still fail if the problem requires preserving original order.
8. **Allocating an auxiliary array and claiming O(1) space:** if buffer size grows with `n`, space cost is O(n) regardless of runtime speed.
9. **Omitting empty arrays, single-element arrays, or all-same-group inputs:** these cases frequently expose index and termination bugs.
10. **Skipping invariants:** before optimizing away swaps, clearly document which regions are already finalized and which remain unprocessed.

## 10. Self-Check Exercises with Solutions

**Question 1.** After in-place even–odd partitioning of `[4, 2, 5, 1, 6, 3]` per the Java code above, what are the boundary and result? **Answer:** `k = 3`, result `[4, 2, 6, 1, 3, 5]`.

**Question 2.** Why doesn't the odd branch at `A[left]` increment `left` after swapping? **Answer:** the element moved from `A[right]` to `A[left]` could be even or odd and has not been checked yet; incrementing immediately could leave an odd number in the even region.

**Question 3.** With `A = [3, 3, 3]` and `pivot = 3`, what bounds does `threeWay` return? **Answer:** `[0, 3]`. Both the less-than and greater-than regions are empty; all three elements sit in the equal-to-pivot group.

**Question 4.** For `A = []`, what do `evenFirst` and `threeWay(A, 2)` return? **Answer:** `0` and `[0, 0]` respectively; there are no elements to process.

**Question 5.** Partition `[5, 2, 3, 4, 1]` so evens come before odds **while preserving relative order**. What is the answer? **Answer:** `[2, 4, 5, 3, 1]`. A two-pointer swap algorithm cannot be assumed stable.

**Question 6.** Why does three-way partitioning still terminate in O(n) iterations even though `i` is not incremented when encountering `> pivot`? **Answer:** every iteration either increments `i` or decrements `gt`; thus the length of the unclassified region `[i, gt]` decreases by `1`.

**Question 7.** When a problem asks for numbers sorted ascending, can you just call `threeWay` with `pivot = 2` and treat it as sorted? **Answer:** no. The three groups are placed in relative order, but elements within the `< 2` and `> 2` groups can still be unsorted.

## 11. Workflow for Applying Partitioning to a New Sequence Problem

Before implementing, explicitly write down the **group criterion**, **number of groups**, **whether order must be preserved**, and **whether mutating the input in-place is allowed**. Next, pick a boundary convention (prefer half-open intervals), state the invariants for classified and unclassified regions, and construct index update branches so the unclassified region **shrinks on every iteration**.

Then trace an array containing elements from every group, an array with many duplicates, and empty/single-element edge cases. At the end, verify **group membership**, **multiset preservation**, **returned boundaries**, and **actual space cost**. These four checks separate an ad-hoc swap loop from a provably correct partitioning algorithm.
