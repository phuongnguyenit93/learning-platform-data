# Quickselect and Continuing on Only One Partition

**Quickselect** is an algorithm for finding the **k-th smallest element** at a specific rank without sorting the entire array. The algorithm uses a **partition** step similar to Quicksort: choose a pivot value, place elements smaller than the pivot on the left and elements larger than the pivot on the right. The crucial distinction is that **Quicksort processes both sides to sort everything; Quickselect continues processing only the single side that can contain the target rank**. When the rank lies within the group of elements equal to the pivot, Quickselect returns immediately.

With a uniformly random pivot within the current range, Quickselect has **expected O(n) time**, while the worst case remains **O(n²)**. An iterative version that partitions directly in-place can use **O(1) auxiliary space**, though it **mutates element positions** and does not produce a sorted array.

This lesson explains the rank definition, three-way partitioning, why only one side is continued, how duplicate keys are handled, invariants and correctness proof, time analysis, a runnable Java 17+ example, edge cases, and implementation pitfalls.

## 1. How Is Rank k Interpreted?

Given an integer array a of n elements. If the entire array is sorted into array b in non-decreasing order, **rank k (0-based)** is the value:

\[
b[k], \qquad 0 \le k < n.
\]

Example:

\[
a=[9,1,5,3,5,7,5,2],\quad
b=[1,2,3,5,5,5,7,9].
\]

| k (0-based) | 1-based wording | Value |
|---:|---|---:|
| 0 | First smallest | 1 |
| 1 | Second smallest | 2 |
| 2 | Third smallest | 3 |
| 3 | Fourth smallest | 5 |
| 4 | Fifth smallest | 5 |
| 5 | Sixth smallest | 5 |
| 6 | Seventh smallest | 7 |
| 7 | Eighth smallest / largest | 9 |

Duplicate values **are still counted individually by occurrence**. Three copies of 5 occupy ranks 3, 4, and 5. If a problem asks for the "fourth smallest" using 1-based counting, the program uses k=3. If it wants the "fourth smallest distinct value," that is **a different problem**, requiring deduplication first or a different counting method.

Quickselect usually returns the **value at the rank**, and does not guarantee returning the first-occurring record when keys are equal. If original indices or record stability are needed, a tie-breaking criterion must be added.

When n=0 or k is outside [0,n-1], no valid rank exists. The algorithm must reject the request immediately instead of trying to read a non-existent pivot.

## 2. Where Do Quicksort and Quickselect Differ?

**Quicksort** partitions and then continues sorting **both sides**, because its output is the entire sorted array. **Quickselect** only needs to determine the value at one position k of the imagined sorted array, so it does not need to order all other elements exactly.

For example, selecting the fourth smallest value of a=[9,1,5,3,5,7,5,2]. If we know there are exactly 3 values smaller than 5, followed by 3 copies equal to 5, then the fourth smallest value is definitely 5. There is no need to sort 1,2,3 or 7,9.

| Criterion | Quicksort | Quickselect |
|---|---|---|
| Result | Sorted array | Single value at rank k |
| After partitioning | Sort remaining unordered sides | **Continue only on the side containing k**, or stop |
| Expected time with random pivot | O(n log n) | **O(n)** |
| Worst case with repeatedly bad pivots | O(n²) | **O(n²)** |
| Upon completion | Values are sorted | Regions are partitioned, not necessarily sorted |

This is the key work-saving idea: **a side that cannot contain the answer gives no reason to process it**. The algorithm can also use a loop instead of recursive calls, since there is only a single branch to follow.

## 3. Three-Way Partitioning for Duplicate Keys

Choose a **pivot value** from an element in the active search range [left,right], inclusive at both ends. **Three-way partitioning** (*Dutch National Flag*) is advantageous when the array contains many equal values.

Use three indices **lt**, **i**, **gt**. Initially:

\[
lt=left,\quad i=left,\quad gt=right.
\]

During partitioning, preserve these regions:

\[
\begin{aligned}
[left,lt) &: \text{all elements } <pivot,\\
[lt,i) &: \text{all elements } =pivot,\\
[i,gt] &: \text{unexamined},\\
(gt,right] &: \text{all elements } >pivot.
\end{aligned}
\]

Loop while i<=gt:

1. If **a[i]<pivot**: swap a[i] with a[lt], then increment both **lt** and **i**.
2. If **a[i]>pivot**: swap a[i] with a[gt], decrement **gt**, and **do not increment i**.
3. If **a[i]==pivot**: increment **i**.

Why must i be held in the second branch? The element swapped from position gt to position i **has not been classified yet**; it could be smaller than, equal to, or larger than the pivot. If i were incremented immediately, an element in the wrong region could be skipped. In the first branch, position lt before the swap belongs to the equal-to-pivot region (or equals i when the equal region is empty), so incrementing i never skips an unclassified element.

When finished, i>gt and the active range becomes:

\[
[left,lt-1] <pivot,\qquad
[lt,gt] =pivot,\qquad
[gt+1,right] >pivot.
\]

**There is no sorting requirement inside each region.** For instance, the group smaller than the pivot may contain 3,1,2 in any order, as long as every value is smaller than the pivot. In-place swapping also does not preserve the relative order of records with equal keys; the algorithm is not stable in the sorting sense.

### Walkthrough with Pivot Equal to 5

Revisit `[9,1,5,3,5,7,5,2]`. Choosing pivot=5, after partitioning we know for sure:

| Part | Values in group | Indices after partitioning |
|---|---|---|
| Less than 5 | 1,2,3 | 0,1,2 |
| Equal to 5 | 5,5,5 | 3,4,5 |
| Greater than 5 | 7,9 | 6,7 |

Internal order within groups may vary; the **boundaries** are fixed: lt=3, gt=5.

- **k=1:** keep only the smaller group, indices [0,2].
- **k=4:** k lies in [3,5], return **5** immediately.
- **k=6:** keep only the larger group, indices [6,7].

There is no need to continue on both sides. When k is in the equal-to-pivot region, the sought value is already known without further sorting.

## 4. Rule for Continuing on Only One Partition

Keep two bounds **left, right** enclosing the unresolved part. After partitioning, use:

~~~text
if k < lt:
    right = lt - 1      // Only the < pivot group remains.
else if k > gt:
    left = gt + 1       // Only the > pivot group remains.
else:
    return pivot        // k belongs to the == pivot group.
~~~

**Important:** k is the **0-based absolute index across the whole array** and does not change across partitions. If k=6 and the retained segment is [6,7], we still compare **k=6** against whole-array indices lt,gt. Only implementations that use k **relative to the subarray** need to adjust k when shifting the left bound; never mix the two coordinate systems.

If multiple elements equal the pivot, all of them appear in [lt,gt]. This allows returning immediately for every rank in that region and avoids repeatedly partitioning identical copies.

**Discarded parts do not need to be sorted.** It suffices to know they lie entirely on the smaller or larger side of the retained part. That is the foundation of Quickselect.

## 5. Complete Pseudocode

~~~text
quickselect(a, k):              // k is 0-based
    if a is empty or k < 0 or k >= n:
        report error

    left = 0
    right = n - 1

    while left <= right:
        pivot = a[random_index_in_[left,right]]

        lt = left
        i = left
        gt = right

        while i <= gt:
            if a[i] < pivot:
                swap(a[i], a[lt])
                lt++
                i++
            else if a[i] > pivot:
                swap(a[i], a[gt])
                gt--
                // Do not increment i in this branch.
            else:
                i++

        if k < lt:
            right = lt - 1
        else if k > gt:
            left = gt + 1
        else:
            return pivot

    report programming invariant error
~~~

The partition step has at least **one element equal to the pivot**, because the pivot is chosen from within the actual range. Therefore, if it does not return immediately, every narrowing step eliminates at least one element. The outer loop cannot run forever for a valid k.

The window **[left,right] is a closed interval**: setting right=lt-1 or left=gt+1 discards the entire equal region and the unneeded region. Changing this to right=lt or left=gt could retain a position outside the target branch, leading to boundary bugs or failing to shrink as proven.

## 6. Proof of Correctness

### Partition Invariant

Initially the smaller, equal, and larger regions are empty; every element in [left,right] is unclassified. The four-region invariant in Section 3 holds.

Each branch of the loop i<=gt decreases the number of unclassified elements by exactly one: either incrementing i or decrementing gt. Elements are moved to the appropriate region according to comparison with the pivot. Hence, after finitely many steps, the unclassified region is empty and the segments [left,lt-1], [lt,gt], [gt+1,right] satisfy <, =, > pivot.

### Rank Selection Invariant

Before the first outer iteration, rank k belongs to the full array. After each narrowing step, discarded parts lie entirely toward lower or higher ranks than the retained candidates, so the value at rank k depends solely on the active range [left,right].

After partitioning:

- If k<lt, everything equal to or greater than the pivot cannot hold such a small rank; **only the smaller region** can still contain the answer.
- If lt<=k<=gt, rank k lies in the region where every element equals the pivot; **returning pivot is correct**.
- If k>gt, everything smaller than or equal to the pivot occupies lower ranks; **only the larger region** remains relevant.

No branch discards the answer. If no result is returned yet, the search interval decreases in length by at least one, so the outer loop terminates after finitely many partitions. Thus Quickselect returns the exact value at rank k.

**Note:** the proof does not require internally sorting discarded elements; only the ordering relationship **between regions** is needed.

## 7. Java 17+: Randomized, Three-Way, Iterative Quickselect

The following implementation takes an int array and 0-based k; it partitions directly on the array and uses **ThreadLocalRandom** to pick a random pivot index within the active range. The returned value **does not depend on which pivot was chosen**, though intermediate array states may differ across runs. In main, calls use copies to preserve the original data.

Save file **`QuickselectDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.concurrent.ThreadLocalRandom;

public class QuickselectDemo {
    static void swap(int[] a, int x, int y) {
        int temp = a[x];
        a[x] = a[y];
        a[y] = temp;
    }

    // k is zero-based. The input array is modified.
    static int kthSmallest(int[] a, int k) {
        Objects.requireNonNull(a, "array");
        if (k < 0 || k >= a.length) {
            throw new IllegalArgumentException("k must be in [0, n-1]");
        }

        int left = 0;
        int right = a.length - 1;

        while (left <= right) {
            int pivotIndex = ThreadLocalRandom.current()
                .nextInt(left, right + 1);
            int pivot = a[pivotIndex];

            int lt = left;
            int i = left;
            int gt = right;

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

            if (k < lt) {
                right = lt - 1;
            } else if (k > gt) {
                left = gt + 1;
            } else {
                return pivot;
            }
        }

        throw new IllegalStateException("unreachable for valid k");
    }

    public static void main(String[] args) {
        int[] data = {9, 1, 5, 3, 5, 7, 5, 2};

        System.out.println("Input: " + Arrays.toString(data));
        System.out.println("Rank 0: " + kthSmallest(data.clone(), 0));
        System.out.println("Rank 3: " + kthSmallest(data.clone(), 3));
        System.out.println("Rank 4: " + kthSmallest(data.clone(), 4));
        System.out.println("Rank 6: " + kthSmallest(data.clone(), 6));
        System.out.println("Rank 7: " + kthSmallest(data.clone(), 7));
        System.out.println("All equal: "
            + kthSmallest(new int[] {4, 4, 4, 4}, 2));
        System.out.println("Negative: "
            + kthSmallest(new int[] {-8, 3, 0, -1}, 1));
        System.out.println("Original intact: " + Arrays.toString(data));
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac QuickselectDemo.java
java QuickselectDemo
~~~

**Exact stdout:**

~~~text
Input: [9, 1, 5, 3, 5, 7, 5, 2]
Rank 0: 1
Rank 3: 5
Rank 4: 5
Rank 6: 7
Rank 7: 9
All equal: 4
Negative: -1
Original intact: [9, 1, 5, 3, 5, 7, 5, 2]
~~~

**Notes on the code:**

- **nextInt(left, right+1)** draws a random index from left to right, because the API's upper bound is exclusive. Index right never exceeds **a.length-1**, so right+1 never overflows int for Java arrays.
- The return value of kthSmallest is the **value**, not the original index of a record.
- Direct comparisons with <, >, == instead of subtracting a[i]-pivot avoid int overflow with Integer.MIN_VALUE and Integer.MAX_VALUE.
- Three-way partitioning handles all-equal arrays well: after one scan, the equal group covers the whole range and the function returns immediately.
- **a.clone()** in main avoids mutating original data across multiple rank tests; the algorithm itself swaps **in-place**. When cloning, the caller incurs **O(n) time and O(n) space** for the copy.
- Null is rejected with NullPointerException via Objects.requireNonNull; empty arrays and k outside [0,n-1] are rejected with IllegalArgumentException.
- After calling kthSmallest(a,k) directly, the array is **not guaranteed to be sorted ascending**. Do not treat it as a sorted array for binary search without sorting separately.

## 8. Why Is the Expected Time O(n)?

With m elements in the current range, the three-way partition step traverses the unexamined region by incrementing i or decrementing gt, thus costing **\(\Theta(m)\)** work.

If consecutive pivots split the range nearly evenly, only one side continues, so the sequence of range sizes takes the form:

\[
n,\ n/2,\ n/4,\ n/8,\ldots
\]

Total partitioning work:

\[
cn+c(n/2)+c(n/4)+\cdots<2cn=O(n).
\]

This is an **illustration** of good splits, not a claim that every pivot splits in half.

When the pivot is chosen **uniformly at random within the active range**, for distinct elements, the probability that the pivot's rank falls in the middle portion of the range is a positive constant (roughly one-half for the middle 50% of ranks). In such a favorable step, the remaining side has size at most about \(3m/4\). Because of the constant favorable probability and linear per-step cost in the remaining segment, total work has **linear expectation** in n:

\[
\mathbb{E}[T(n)]=O(n).
\]

With many duplicate keys, three-way partitioning can stop even earlier when k belongs to the equal-to-pivot group. ThreadLocalRandom uses a pseudorandom generator; expectation theory assumes uniformly random pivot selection and does not guarantee a fixed runtime on **any single individual run**.

### Worst Case O(n²)

If the pivot is always the minimum or maximum element of the range while k must continue on the remaining side, each step may eliminate only **one** element. Partitions must then process n, n-1, n-2,... elements in sequence. Sum:

\[
n+(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

For example, if a fixed pivot rule repeatedly picks the smallest element while searching for the largest element, ranges shrink very slowly. A random pivot reduces the probability of consecutive bad picks, but **does not eliminate the worst case**.

To obtain a **worst-case O(n)** upper bound, there are guaranteed pivot-selection methods such as **median of medians (BFPRT)** or suitable hybrid strategies (*introselect*). The Java code in Section 7 is randomized Quickselect, not BFPRT.

### Auxiliary Space

- Iterative and in-place swaps: **O(1)** pointer/pivot variables, excluding the input array.
- Single-sided recursive implementation: stack memory depends on recursion depth; worst case can be **O(n)** call frames.
- If the array must remain unmodified, an **O(n)** copy must be made; this is the cost of the input-preservation contract, distinct from the auxiliary space of the in-place function itself.

## 9. When to Choose Quickselect?

| Approach | Suitable when | Trade-off |
|---|---|---|
| Sort all then read b[k] | Full order or **multiple k queries** on the same data needed | Full comparison sort usually O(n log n) |
| **Randomized Quickselect** | One value at rank k needed, mutating array allowed | O(n) expected, O(n²) worst-case |
| Heap keeping k+1 smallest values | k is small and data is processed as a stream | Usually O(n log(k+1)) time, O(k+1) space |
| Counting / frequency | Integer keys in a small value range R | Can find rank in O(n+R), using O(R) counting space |
| Median of medians | Worst-case linear bound must be guaranteed | O(n) worst-case with proper algorithm, usually more complex |

If the **r-th largest value** (1-based r) is needed, call the smallest-rank function with **n-r** (0-based k), after validating 1<=r<=n.

If the **k smallest elements** are needed rather than just the element at rank k-1, Quickselect can identify the threshold and partition, but the extracted group of k elements is **not inherently ordered**. If the user requires a sorted result, sort the selected elements separately.

## 10. Edge Cases

| Case | Behavior to verify |
|---|---|
| n=0 | No valid rank; must throw/report error |
| k<0 or k>=n | Report error before reading pivot |
| n=1, k=0 | Return the sole element |
| k=0 | Return minimum value |
| k=n-1 | Return maximum value |
| All values equal | Equal-to-pivot region covers whole range; returns after one partition pass |
| Multiple copies of value at rank k | Returns the same value for every k in the equal group |
| Negative values and int bounds | Direct comparisons avoid overflowing subtraction |
| Already ascending or descending array | Result must be right; random pivot reduces bias of fixed rules |
| Input must not be mutated | Use clone or choose another algorithm; account for copy cost |
| Records with equal keys but different payloads | Correct value does not imply stability or tie-broken record identity |

In testing, Quickselect can be cross-checked by **sorting a copy** and reading the element at k. Across many small random arrays, iterate through every valid k; add heavy-duplicate cases, sorted sequences, reversed sequences, negative numbers, and extreme int values. This checks the entire algorithm, not just one favorable example.

## 11. Common Mistakes

1. **Continuing on both sides**, doing redundant Quicksort-like work when only one rank is needed.
2. **Keeping the wrong side:** k<lt needs the smaller part, k>gt needs the larger part, k in [lt,gt] returns immediately.
3. **Confusing 1-based and 0-based k:** the first smallest element corresponds to k=0 in the Java code.
4. **Ignoring the equal-to-pivot group:** many duplicates can cause a two-way algorithm to do extra work or blur rank determination.
5. **Incrementing i after swapping a[i] with a[gt]**, leaving the newly moved element at i unexamined.
6. **Using condition i<gt** and skipping the last position of the unclassified region.
7. **Mixing up closed-interval bounds:** smaller is [left,lt-1], equal is [lt,gt], larger is [gt+1,right].
8. **Adjusting k to new bounds** when the code still uses whole-array absolute indices.
9. **Assuming every partition splits near evenly:** an extreme pivot may eliminate only one element.
10. **Claiming O(n) for all inputs:** randomized Quickselect only guarantees expected O(n); worst case can be O(n²).
11. **Assuming the array is sorted after selection:** Quickselect does not fully sort other regions.
12. **Forgetting swap side effects:** must copy when mutating the source array is prohibited.
13. **Ignoring clone cost:** in-place auxiliary space is O(1), but copying is O(n).
14. **Comparing via int subtraction:** can overflow; use comparison operators.
15. **Failing to validate k**, especially with empty arrays.

## 12. Self-Check Exercises

**Exercise 1.** Given [8,2,5,1,5,6], pivot=5. How many elements are in the smaller, equal, and larger regions? For k=3, does Quickselect need to continue?

*Answer:* Each region has 2 elements; the equal-to-pivot group occupies indices 2..3, so k=3 returns **5** immediately.

**Exercise 2.** After partitioning, lt=4, gt=6. State the action for k=2, k=5, and k=8.

*Answer:* For k=2, right=3. For k=5, return pivot. For k=8, left=7.

**Exercise 3.** Why is i not incremented after swapping with a[gt] when a[i]>pivot?

*Answer:* The value moved to i from gt has not been classified yet and could belong to any region. a[i] must be re-examined on the next iteration.

**Exercise 4.** With 8 values, to get the **fourth smallest** element in 1-based counting, what k must be passed?

*Answer:* **k=3**.

**Exercise 5.** Why does Quickselect have expected O(n) while randomized Quicksort has expected O(n log n)?

*Answer:* After partitioning, Quickselect solves **only one side** containing k; Quicksort solves both sides to sort everything. The total number of elements Quickselect processes across random partitions has linear expectation.

**Exercise 6.** After running kthSmallest, can the swapped array be used as a sorted array?

*Answer:* **No.** The function only guarantees the right value at rank k; other regions may still be unsorted.

**Summary:** Quickselect partitions around a pivot, determines whether rank k lies in the smaller side, larger side, or equal-to-pivot group, and then **continues on only one side** or stops. **Three-way partitioning** handles duplicate keys effectively; randomized pivot selection yields **expected O(n) time** and an iterative in-place implementation uses **O(1) auxiliary space**, though worst-case O(n²) remains possible and the input array may be modified.