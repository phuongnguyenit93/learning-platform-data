# Three-Way Partitioning with Many Duplicate Keys

In **comparison sorting**, *partitioning* splits a data segment around a **pivot** value. When many elements share the same key, **three-way partitioning** (also called *Dutch National Flag partitioning*) is often more effective than two-way splitting: in a single scan, it cleanly separates elements **less than**, **equal to**, and **greater than** the pivot.

The key insight: elements **equal to the pivot are already in their final group**, so a quicksort-style algorithm **does not need to pass that group into recursive calls**. When data contains heavy key duplication, this avoids uselessly reprocessing equal copies.

This lesson covers defining the three regions, the loop invariant, proving termination/correctness, applying it in quicksort, cost analysis, and a complete Java 17+ program.

## 1. What Is Three-Way Partitioning?

Suppose we partition the **closed index range `[lo, hi]`** of array `a` around pivot `p`. The result requires two boundaries `lt` and `gt` satisfying:

- Left region `a[lo .. lt-1]`: all elements **< p**.
- Middle region `a[lt .. gt]`: all elements **= p**.
- Right region `a[gt+1 .. hi]`: all elements **> p**.

Together, the three regions must contain **the exact original elements of the range**, including multiplicities; no element may be dropped or fabricated. Elements inside `< p` and `> p` **do not yet have to be sorted internally**.

Example segment:

```text
Data:  [2, 3, 2, 1, 2, 3, 1, 2, 0]
pivot = 2

One valid partition result:
[1, 0, 1 | 2, 2, 2, 2 | 3, 3]
   < 2          = 2       > 2

Group counts: 3 | 4 | 2
Boundaries: lt = 3, gt = 6 (0-based indexing)
```

This is just **one valid arrangement** after partitioning. Depending on swap order, the left region could be `[1,1,0]` or `[0,1,1]`; what is mandatory is **the relation to the pivot and the count in each group**, not internal order.

### Why Can Two-Way Partitioning Struggle on Duplicates?

Some binary partitions split into `<= pivot` and `> pivot` (or `< pivot` and `>= pivot`). When many keys are equal, copies can still be pushed into subproblems, causing repeated comparisons. Extremely lopsided splits (e.g., peeling off one element at a time) can degrade quicksort to **O(n²)**.

Not **every** two-way quicksort handles duplicate keys poorly: variants like Hoare partitioning behave differently. The specific advantage of three-way partitioning is **isolating the entire equal-to-pivot block in one pass** and excluding it from further recursion.

## 2. Four Regions During Processing

To produce the **final three regions**, during scanning we maintain **four temporary regions** and three indices `lt`, `i`, `gt`:

```text
lo                                                    hi
|   < pivot   |   = pivot   |    UNKNOWN      |   > pivot   |
lo          lt-1 lt        i-1 i            gt gt+1      hi
```

Specifically:

1. `a[lo .. lt-1] < pivot`: processed smaller group.
2. `a[lt .. i-1] == pivot`: processed equal group.
3. `a[i .. gt]`: **unclassified** group.
4. `a[gt+1 .. hi] > pivot`: processed larger group.

In the example using `a[lo]` as the pivot, initialize:

```text
pivot = a[lo]
lt = lo
i  = lo + 1
gt = hi
```

Since `a[lo] == pivot`, the equal region initially holds one element. Both the processed smaller and larger regions are empty; the unknown region spans `lo+1` through `hi`.

**Index interval convention:** Regions are **closed ranges**; an empty region is represented by start > end (e.g., `i > gt`). Partitioning a subrange must not alter any element outside `[lo, hi]`.

## 3. Three Cases When Inspecting `a[i]`

While `i <= gt`, element `a[i]` is unclassified. Compare it with `pivot`:

**Case A — `a[i] < pivot`**

Swap `a[i]` with `a[lt]`, then increment **both `lt` and `i`**.

- The smaller-than-pivot value moves to the end of the left region.
- The equal-to-pivot value that sat at `lt` moves to the old `i` (unless both indices coincide, a self-swap).
- After incrementing both pointers, both processed regions satisfy the invariant.

**Case B — `a[i] == pivot`**

Increment only **`i`**. This element extends the equal-to-pivot region; no swap is needed.

**Case C — `a[i] > pivot`**

Swap `a[i]` with `a[gt]`, then **decrement `gt` without incrementing `i`**.

- The larger value moves into the right region.
- The element arriving at `i` came from the **unknown** region, so it could be `<`, `=`, or `>` the pivot.
- Incrementing `i` immediately would **skip** classifying that newly swapped element: this is the most critical mistake in the algorithm.

Core snippet:

```java
int pivot = a[lo];
int lt = lo;
int i = lo + 1;
int gt = hi;

while (i <= gt) {
    if (a[i] < pivot) {
        swap(a, lt, i);
        lt++;
        i++;
    } else if (a[i] > pivot) {
        swap(a, i, gt);
        gt--;          // Keep i unchanged: incoming element is unknown
    } else {
        i++;
    }
}
// Result: a[lo..lt-1] < pivot; a[lt..gt] == pivot;
//         a[gt+1..hi] > pivot
```

This is an **illustrative snippet** requiring a `swap` method and input data; the complete Java file is in Section 8.

### Viewing Progress Through the "Unknown Region"

Each iteration classifies **exactly one element** from the unknown region:

- Less-than branch: `i++`, unknown shrinks from the left.
- Equal-to branch: `i++`, unknown shrinks from the left.
- Greater-than branch: `gt--`, unknown shrinks from the right, and position `i` is re-examined.

We never need to predict what arrives from the right. The algorithm guarantees every unclassified element is examined before terminating.

## 4. Proving Correctness with a Loop Invariant

Assume valid input bounds `0 <= lo <= hi < a.length`; `pivot` is stored in a separate variable so even as `a[lo]` changes during swaps, **the pivot value never changes**.

**Invariant I:** Before each iteration, the four regions satisfy:

1. Every value in `[lo, lt)` is strictly less than `pivot`.
2. Every value in `[lt, i)` is equal to `pivot`.
3. Elements in `[i, gt]` have no comparison constraint yet.
4. Every value in `(gt, hi]` is strictly greater than `pivot`.
5. Elements outside `[lo, hi]` remain untouched; inside the partitioned range, every operation is a swap, preserving the **multiset** of values.

**Initialization:** `lt=lo` makes the less-than region empty. `i=lo+1` makes the equal region hold `a[lo]=pivot`. `gt=hi` makes the greater-than region empty. All conditions hold.

**Maintenance:** Check each of the three branches from Section 3:

- Less than: moves a strictly smaller value to `lt`; `i` receives an equal-to-pivot value from the equal region, so after advancing both `lt` and `i`, both processed regions remain valid.
- Equal: incrementing `i` absorbs the equal element into the equal region.
- Greater than: moves a strictly larger value to `gt`; decrementing `gt` places it inside the greater-than region, while the element moved into `i` remains in the unknown region.

Thus the invariant holds after every iteration.

**Termination:** The loop exits when `i > gt`, making the unknown region empty. By the invariant, **all of `[lo,hi]` is divided into three groups with exact relations to `pivot`**. Multiset preservation guarantees no element is lost or duplicated. Boundaries `lt` and `gt` pinpoint the equal-to-pivot region.

### Proving Loop Termination

Choose the non-negative integer quantity `V = gt - i + 1` while `i <= gt`, which is **the number of unclassified elements**.

- In the less-than or equal branch, `i` increases by 1 so `V` decreases by 1.
- In the greater-than branch, `gt` decreases by 1 so `V` also decreases by 1.
- `V` stays non-negative while the loop runs and eventually reaches 0.

Since `V` strictly decreases each iteration, the loop terminates. There are exactly `hi - lo` classification iterations after picking `a[lo]` as pivot, since `lo` starts in the equal region. Each iteration takes finitely many comparisons/swaps, so **partitioning a segment of length `m = hi−lo+1` runs in `Θ(m)` time** with **`O(1)` auxiliary space**.

## 5. Why Is Three-Way Partitioning Useful for Quicksort?

Quicksort follows the pattern:

1. Pick a pivot inside the range to sort.
2. Partition around the pivot.
3. Recursively sort elements **less than** and **greater than** the pivot.
4. **Skip re-sorting the equal region** because all its elements share the same key and already lie after all smaller elements and before all larger elements.

After partitioning returns `lt, gt`:

```text
quicksort(a, lo, lt-1)  // region < pivot
     a[lt..gt]          // region = pivot: skip
quicksort(a, gt+1, hi)  // region > pivot
```

If the whole range shares one key, **the entire range becomes the equal region after one pass**, leaving zero subproblems. This is a major advantage on data with heavy duplication.

Example:

```text
a = [7, 7, 7, 7, 7, 7, 7]
pivot = 7

< 7: empty       = 7: all 7 elements       > 7: empty
No recursive calls on any element.
```

Another class of applications is **quickselect**: after partitioning, if the k-th rank lands inside the equal region, the target key is already found; otherwise, continue into **only the one side** containing `k`. However, returning an order statistic, index management, and quickselect's complexity constitute a separate problem and do not imply the whole array is sorted.

## 6. Time and Space Complexity

Let `n` be total elements and `m` be the length of a partitioned segment.

| Operation or Case | Time | Auxiliary Space |
| --- | --- | --- |
| Three-way partition of segment of length `m` | **Θ(m)** | **O(1)** |
| Three-way quicksort, random pivot, average/expected | **O(n log n)** | Depends on recursion implementation |
| All `n` elements equal | **Θ(n)** for full three-way sort | O(1) for partition, plus stack |
| Quicksort worst case (consistently skewed pivots) | **O(n²)** | Depends on stack-depth bounding |
| Inspecting equal-to-pivot region after partition | **O(1)** to get both bounds | No need to re-scan equal elements |

**Time explanation:**

- One partition pass takes **O(m)** operations because each loop step reduces unclassified elements by one.
- When pivots split subproblems fairly evenly, a recurrence like `T(n) = T(n₁) + T(n₂) + Θ(n)` with `n₁+n₂ <= n−1` yields roughly O(n log n).
- When **all elements are equal**, `n₁=n₂=0` after the first partition, so sorting completes in O(n).
- If data consists mostly of distinct keys and pivots are repeatedly skewed (e.g., smaller group empty, larger group near `n`), total work can still reach O(n²). **Three-way partitioning alone does not eliminate quicksort's worst case**.
- Picking pivots **randomly** avoids systematic skew on fixed input patterns and gives **expected** O(n log n) analysis, though not a worst-case guarantee for every run.

**Space explanation:** In-place partitioning needs three indices and a pivot, hence O(1). Writing quicksort with two direct recursive calls can create O(n) stack depth in the worst case. In Section 8's program, we **recurse only on the smaller side** and loop over the larger side; this keeps **O(log n) worst-case call depth**, even though worst-case time stays O(n²). Do not call all of quicksort "O(1) space" merely because partitioning is in-place.

### How Many Duplicates Count as "Many"?

There is no fixed threshold beyond which three-way always beats every alternative: outcome depends on pivot choice, duplication density, swap volume, comparison cost, memory behavior, and the two-way implementation.

On data with **very few distinct keys and huge numbers of copies**, large equal regions shrink subproblems dramatically. On mostly distinct keys, equal regions typically have length 1 and overall behavior stays close to standard quicksort; measure actual performance when choosing an algorithm for large systems.

## 7. Pivot Selection and Stability

### Pivot Selection

In the standalone partition example, we use **`a[lo]`** as pivot so the invariant is easy to check. Inside quicksort, always picking the first element on structured data can cause severe skew. A common improvement is:

1. Pick a random pivot index in **[lo, hi]**.
2. Swap that element to position `lo`.
3. Run three-way partitioning using `a[lo]` as the pivot.

You can also use "median-of-three" or combine strategies; none of these alone create an absolute worst-case guarantee.

### Three-Way Partitioning Is Usually **Unstable**

**Stability** means two records with equal keys preserve their original arrival order. In-place Dutch National Flag partitioning uses **long-distance swaps**, so it is **not guaranteed stable**. On `int` arrays, equal copies look identical, yet on objects carrying keys and payloads (e.g., IDs), ID order can be scrambled.

If the problem requires keeping equal-key record order, pick a guaranteed-stable algorithm/structure (or use extra buffers for stable partitioning). Grouping equal-to-pivot elements contiguously **does not mean** their internal relative order is preserved.

### Arithmetic and Comparisons

For `int` keys, use `a[i] < pivot` and `a[i] > pivot`. Do not compare via subtraction `a[i] - pivot`, which can overflow on `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.

For objects, use a consistent `Comparator`; the three groups are determined by the sign of `compare(element, pivot)`. If the comparator is inconsistent or mutates mid-sort, the partition invariant breaks down.

## 8. Runnable Java 17+ Program

The program below implements:

- `partition3`: partitions a range around its first element, returning boundaries `lt` and `gt`.
- `quickSort3`: three-way quicksort with **random pivot selection** swapped to the start of the range.
- **Stack-depth bounding:** recurses on the smaller side and loops over the larger side.
- `isValidPartition`: checks the three groups in the full-array example.
- Tests: many duplicates, all equal keys, empty array, singleton, and negative numbers.

Save as **`ThreeWayPartitionDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public class ThreeWayPartitionDemo {
    record Bounds(int lt, int gt) {}

    static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    // Partitions closed range [lo, hi]; pivot is a[lo].
    static Bounds partition3(int[] a, int lo, int hi) {
        Objects.requireNonNull(a, "array must not be null");
        if (lo < 0 || lo > hi || hi >= a.length) {
            throw new IllegalArgumentException("invalid nonempty range");
        }

        int pivot = a[lo];
        int lt = lo;
        int i = lo + 1;
        int gt = hi;

        while (i <= gt) {
            if (a[i] < pivot) {
                swap(a, lt, i);
                lt++;
                i++;
            } else if (a[i] > pivot) {
                swap(a, i, gt);
                gt--; // Do not increment i: incoming element is unexamined
            } else {
                i++;
            }
        }
        return new Bounds(lt, gt);
    }

    // Sorts in-place; handles empty and single-element arrays.
    static void quickSort3(int[] a) {
        Objects.requireNonNull(a, "array must not be null");
        Random random = new Random();
        quickSort3(a, 0, a.length - 1, random);
    }

    // Recurses only on smaller side, loops on larger side.
    private static void quickSort3(
            int[] a, int lo, int hi, Random random) {
        while (lo < hi) {
            int pivotIndex = lo + random.nextInt(hi - lo + 1);
            swap(a, lo, pivotIndex);
            Bounds bounds = partition3(a, lo, hi);

            int leftLength = bounds.lt() - lo;
            int rightLength = hi - bounds.gt();

            if (leftLength < rightLength) {
                quickSort3(a, lo, bounds.lt() - 1, random);
                lo = bounds.gt() + 1;
            } else {
                quickSort3(a, bounds.gt() + 1, hi, random);
                hi = bounds.lt() - 1;
            }
        }
    }

    // Used only for full-array partition example.
    static boolean isValidPartition(
            int[] a, int pivot, Bounds bounds) {
        for (int i = 0; i < bounds.lt(); i++) {
            if (a[i] >= pivot) return false;
        }
        for (int i = bounds.lt(); i <= bounds.gt(); i++) {
            if (a[i] != pivot) return false;
        }
        for (int i = bounds.gt() + 1; i < a.length; i++) {
            if (a[i] <= pivot) return false;
        }
        return true;
    }

    public static void main(String[] args) {
        int[] demo = {2, 3, 2, 1, 2, 3, 1, 2, 0};
        int pivot = demo[0];
        Bounds bounds = partition3(demo, 0, demo.length - 1);

        int lessCount = bounds.lt();
        int equalCount = bounds.gt() - bounds.lt() + 1;
        int greaterCount = demo.length - bounds.gt() - 1;

        System.out.println("Group counts (<,=,>): "
                + lessCount + ", " + equalCount + ", "
                + greaterCount);
        System.out.println("Equal block: "
                + Arrays.toString(Arrays.copyOfRange(
                        demo, bounds.lt(), bounds.gt() + 1)));
        System.out.println("Partition valid: "
                + isValidPartition(demo, pivot, bounds));

        int[] values = {5, 1, 5, 3, 2, 5, 1, 4, 3, 5, 0};
        quickSort3(values);
        System.out.println("Sorted: " + Arrays.toString(values));

        int[] allEqual = {7, 7, 7, 7, 7};
        quickSort3(allEqual);
        System.out.println("All equal: "
                + Arrays.toString(allEqual));

        int[] negative = {0, -3, 2, -3, 0, -1};
        quickSort3(negative);
        System.out.println("Negatives: "
                + Arrays.toString(negative));

        int[] empty = {};
        quickSort3(empty);
        System.out.println("Empty: " + Arrays.toString(empty));

        int[] one = {42};
        quickSort3(one);
        System.out.println("Single: " + Arrays.toString(one));
    }
}
```

Compile and run commands (JDK 17 or later):

```bash
javac ThreeWayPartitionDemo.java
java ThreeWayPartitionDemo
```

**Stdout** (independent of random pivot positions across sort runs since final output is ascending):

```text
Group counts (<,=,>): 3, 4, 2
Equal block: [2, 2, 2, 2]
Partition valid: true
Sorted: [0, 1, 1, 2, 3, 3, 4, 5, 5, 5, 5]
All equal: [7, 7, 7, 7, 7]
Negatives: [-3, -3, -1, 0, 0, 2]
Empty: []
Single: [42]
```

**Explanation:**

- In the partition example, `pivot=2`; there are three smaller values (`1,1,0`), four equal values, and two larger values (`3,3`). The equal-region bounds are **`lt=3, gt=6`**.
- `Arrays.copyOfRange(demo, lt, gt+1)` only copies the **equal block** for display; `partition3` itself **allocates no subarrays**.
- `isValidPartition` checks the three-region relations for the **full-array partition** demo. This check is an illustration helper, not part of quicksort's partition loop.
- `quickSort3` mutates the passed array **in-place**. For empty and single-element arrays, `lo >= hi` so the loop does not run.
- Final sorted output is always non-decreasing, regardless of intermediate swap sequences from random pivots.

### Why Does This Version Have O(log n) Stack Even Under Skewed Partitions?

Suppose each segment has `m` elements. After partitioning, the two regions left to sort have sizes `l` and `r` with `l + r <= m - 1`. We **recurse on the smaller side**, whose size is at most `(m-1)/2`; the larger side is handled by the `while` loop in the **same stack frame**. Because problem size at every recursive frame drops by at least roughly half, maximum stack depth is O(log n) even when one side is huge. This does **not** turn O(n²) worst-case time into O(n log n); it only bounds stack space.

In the code, the recursive call on the smaller side may be invoked with `lo > hi` (empty region). Since `while(lo < hi)` returns immediately, that is valid.

## 9. Common Mistakes

1. **Incrementing `i` after swapping `a[i]` with `a[gt]`.** The element newly placed at `i` is unclassified; keep `i` unchanged and only decrement `gt`.
2. **Forgetting to increment `lt` in the less-than branch.** The less-than region fails to expand, breaking the four-region invariant.
3. **Reading `a[lo]` directly as pivot instead of saving it separately.** After swaps, the value at `a[lo]` can change; save `int pivot = a[lo]` before the loop.
4. **Assuming elements inside all three regions are internally sorted.** Partitioning guarantees only relations to the pivot, not full ascending order.
5. **Recursing on the equal region too.** Three-way partitioning aims to skip all equal-to-pivot elements next; recursing into it creates wasted work.
6. **Confusing subrange indices with whole-array indices.** When working on `[lo,hi]`, swap only within that range; `lt` and `gt` are **absolute array indices**.
7. **Equating partition complexity with sort complexity.** One `O(m)` partition pass does not make full quicksort `O(n)`, because there are multiple partition levels.
8. **Calling the algorithm stable because equal values sit together.** Swaps scramble the original order of equal-key records.
9. **Comparing keys via subtraction.** For `int`, subtraction can overflow; compare directly or use a comparator.
10. **Picking the first pivot and claiming quicksort is always O(n log n).** Quicksort still has an O(n²) worst case; random pivots only yield an expected bound.
11. **Wrong loop stopping condition.** Only when `i > gt` is the unknown region empty. Stopping at `i == gt` leaves one element unclassified.
12. **Assuming all equal copies are identical records.** For objects carrying keys and IDs, copies sharing a key can still differ in ID; if ID order must be preserved, use a stable strategy.

## 10. Self-Check Questions with Answers

**Question 1.** For `a=[2,3,2,1,2,3,1,2,0]` and `pivot=2`, how many elements are in each of the three final regions?

**Answer:** Less than 2 has 3 elements (`1,1,0`), equal to 2 has 4 elements, and greater than 2 has 2 elements (`3,3`). The equal-region bounds are `lt=3, gt=6` when partitioning the full array.

**Question 2.** Why must `i` stay unchanged after the `a[i] > pivot` branch?

**Answer:** Because `a[gt]` came from the unclassified region. Swapping moves an unknown value from `gt` to `i`; incrementing `i` right away skips examining that value and risks leaving it in the wrong region.

**Question 3.** Which invariant is most critical for proving termination?

**Answer:** The length of the unknown region `gt-i+1` is a non-negative integer while the loop runs and shrinks by exactly 1 on each pass: less-than/equal increments `i`; greater-than decrements `gt`. No infinite strictly decreasing sequence exists in non-negative integers.

**Question 4.** An array has 1,000 elements all equal to 7. How many non-empty subproblems does three-way quicksort process after the first partition?

**Answer:** **0.** All elements land in the equal region; the first O(n) partition already leaves the array ordered.

**Question 5.** Does three-way partitioning guarantee O(n log n) worst-case quicksort time?

**Answer:** **No.** If keys are mostly distinct and pivots repeatedly cause skewed splits, O(n²) still occurs. Randomizing pivots provides expected O(n log n), not a guarantee for every run.

**Question 6.** After partitioning with `pivot=4`, a range has groups `[1,3,2] | [4,4] | [7,5]`. Is it completely sorted?

**Answer:** **No.** The groups satisfy relations to the pivot, yet the `<4` group has 3 before 2 and the `>4` group has 7 before 5. Both outer groups still need sorting.

**Question 7.** Does three-way partitioning preserve the order of records with equal keys?

**Answer:** Not guaranteed. In-place swapping changes relative order; to guarantee stability, use an algorithm/partitioning approach committed to preserving order.

**Question 8.** Why does "recurse on the smaller side, loop on the larger side" reduce stack usage?

**Answer:** The smaller side has size at most half the current range, so every recursive frame shrinks remaining work rapidly. The larger side reuses the same stack frame, bounding stack depth to O(log n) even under skewed splits.

## Remember

Three-way partitioning splits a segment around a pivot into **`< pivot | = pivot | > pivot`** by maintaining four regions while scanning: less-than, equal-to, unknown, and greater-than. Use three indices `lt, i, gt`; **increment `i` only once `a[i]` is classified**, keeping `i` unchanged when swapping with `gt`. The loop runs in **Θ(m)** on an `m`-element range using **O(1)** auxiliary memory and returns the two boundaries of the equal block. In quicksort, **skipping the equal-to-pivot block** avoids reprocessing duplicate keys; expected time is O(n log n), dropping to Θ(n) when all keys are equal, though worst-case time remains O(n²).