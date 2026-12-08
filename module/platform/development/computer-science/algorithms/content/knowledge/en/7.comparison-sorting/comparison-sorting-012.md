# Natural Merge Sort, TimSort, and Exploiting Pre-Ordered Runs

Real-world arrays are rarely completely random. They may already be nearly ascending, consist of several pre-sorted segments, result from concatenating ordered sources, or have only a few modified elements. **Natural merge sort** and **TimSort** exploit this structure to avoid re-sorting everything from scratch.

Within **comparison sorting**, two approaches must be distinguished:

- **Fixed-split merge sort:** splits the array in half by index, sorts each half, and merges; typically performs O(n log n) work even on an ascending input unless the implementation checks for existing order.
- **Natural merge sort:** detects contiguous already-ordered segments called **runs**, then merges those segments.
- **TimSort:** an adaptive, stable sorting algorithm combining **natural runs**, **binary insertion sort** for short runs, a stack-based run merging policy, and merge optimizations like **galloping**. It is not merely a renamed merge sort.

This lesson explains the mechanics, stability conditions, invariants, complexity, and how to read an illustrative Java 17+ implementation. The complete Java program below **implements a simple natural merge sort**; TimSort is presented conceptually, **without claiming that program is a TimSort implementation**.

## 1. What Is a Run and Why Does Detecting Runs Help?

A **run** is a contiguous array segment that is already ordered under the comparator. For integer keys in ascending order, a non-decreasing run satisfies:

`A[i].key ≤ A[i+1].key` for every adjacent pair in the run.

Example:

```text
Array:      [1, 3, 5, 2, 4, 6, 7]
First run:  [1, 3, 5]
Second run:          [2, 4, 6, 7]
Merged:     [1, 2, 3, 4, 5, 6, 7]
```

Instead of unnecessarily splitting into tiny fixed pieces, the algorithm detects **two already-ascending runs** and only needs to merge them. If the entire array is already ascending, it forms **one run**; zero merge passes are needed.

Two common detection directions exist:

1. **Non-decreasing run:** keys may be equal; scan while `previous ≤ next`.
2. **Strictly descending run:** keys must strictly decrease; scan while `previous > next`, then reverse the run to make it non-decreasing.

For a **stable** sort, the word **strictly** is crucial. Suppose input is `[(3,A),(3,B),(2,C)]`, compared only by numeric key. Treating the whole slice as one "non-increasing" run and reversing it yields `[(2,C),(3,B),(3,A)]`: the two key-`3` records swapped `A` and `B`, breaking stability. By reversing only **strictly descending** runs, equal-key records never belong to the same reversed run, so their order can be preserved through stable merging.

### How Do Natural Runs Differ from Fixed Runs?

A basic **bottom-up** merge sort can start with every element as a run of length 1, then merge into lengths 2, 4, 8... It fails to take full advantage of existing ordered segments. Natural merge sort replaces fixed splitting with **scanning the array to detect actual run lengths**. The initial run count `r` reflects to some degree how ordered the data already is.

Note: fewer runs do not automatically guarantee fewer comparisons in every implementation. Performance also depends on **how run pairs are chosen to merge** and how the merge operation is implemented.

## 2. Stably Merging Two Runs with Two Pointers

Suppose two adjacent segments `A[left .. mid)` and `A[mid .. right)` are already sorted non-decreasingly. Use two pointers `i=left`, `j=mid` and a buffer `temp` to output the smaller element step by step.

```text
ALGORITHM STABLE_MERGE(A, temp, left, mid, right)
    i <- left
    j <- mid
    k <- left

    WHILE i < mid AND j < right DO
        IF KEY(A[i]) <= KEY(A[j]) THEN
            temp[k] <- A[i]
            i <- i + 1
        ELSE
            temp[k] <- A[j]
            j <- j + 1
        END IF
        k <- k + 1
    END WHILE

    COPY all remaining items from the left run into temp
    COPY all remaining items from the right run into temp
    COPY temp[left .. right) back to A[left .. right)
END ALGORITHM
```

**The stability decision point:** when two keys are **equal**, pick the element from the **left run first** via `≤`. Elements within each run are already stably ordered; preferring the left run preserves arrival order across the two runs. Replacing `≤` with `<` can pick a right-run element ahead of an equal-key left-run element, breaking stability.

**Merge invariant:** `temp[left .. k)` contains the exact `k-left` smallest elements taken from the two runs, in non-decreasing order while preserving relative order among equal keys. At each step, at least one pointer advances; once one run is exhausted, copying the remainder of the other run suffices.

Merging two runs of total length `m` takes **O(m)** time, since each element is read/written a constant number of times. With standard buffering, merge auxiliary space can reach O(m), and the sample program pre-allocates an O(n) buffer for the entire array.

## 3. Natural Merge Sort: Procedure and Invariant

A straightforward version follows these steps:

1. Scan left to right, identifying non-decreasing or **strictly** descending runs; reverse strictly descending runs so they become non-decreasing.
2. Store the **end boundary** of each run as half-open intervals `[start,end)`.
3. Merge adjacent pairs of runs left to right to form larger runs. If an odd run remains at the end of a pass, carry it forward unchanged to the next pass.
4. Repeat step 3 until a single run spans the entire array.

High-level pseudocode:

```text
ALGORITHM NATURAL_MERGE_SORT(A)
    runs <- DETECT_AND_NORMALIZE_RUNS(A)

    WHILE COUNT(runs) > 1 DO
        nextRuns <- empty list

        FOR EACH adjacent pair of runs (L, R) DO
            STABLE_MERGE(A, buffer, L.start, L.end, R.end)
            ADD merged run [L.start, R.end) TO nextRuns
        END FOR

        IF an unpaired last run exists THEN
            ADD that run TO nextRuns
        END IF

        runs <- nextRuns
    END WHILE
END ALGORITHM
```

This is illustrative pseudocode, not a specific programming language. `DETECT_AND_NORMALIZE_RUNS` must reverse only **strictly** descending runs if stability is required.

**Run-level invariant:** before each merge pass, consecutive runs in the list partition the full array without overlap, and each run is **stably sorted over the elements originating in that run**. Merging two runs with the left-on-tie rule maintains non-decreasing order and relative order. An unpaired run remains unchanged. When one run remains, the whole array is stably sorted.

**Termination:** if `r>1` runs exist, after one pass only `ceil(r/2)` runs remain, strictly less than `r`; eventually exactly one run remains.

### Example of Two Merge Passes

Suppose after detection there are four runs:

```text
R1 = [1, 4, 8]
R2 = [2, 6]
R3 = [0, 5, 9]
R4 = [3, 7]

Pass 1:
merge(R1,R2) = [1, 2, 4, 6, 8]
merge(R3,R4) = [0, 3, 5, 7, 9]

Pass 2:
merge([1,2,4,6,8], [0,3,5,7,9])
    = [0,1,2,3,4,5,6,7,8,9]
```

There is no need to split each run down to length 1 as in basic bottom-up merge sort. Still, each merge must read and write elements across the merged range; detecting runs does not make the whole sort O(r).

## 4. Complexity of Natural Merge Sort by Run Count

Let `n` be the number of elements and `r` be the number of runs detected in the initial scan.

- **Run detection and normalization:** O(n) time because each element is scanned and reversed at most a constant number of times.
- **Merge rounds:** O(log r) when pairing adjacent runs round by round.
- **Cost per round:** O(n) in cases where nearly all elements participate in merges during that round.
- **Total time:** **O(n(1 + log r))** for the round-by-round pairwise merge version described; since `1 ≤ r ≤ n` for `n > 0`, worst-case time is **O(n log n)**.
- **Auxiliary space:** O(n) when using a merge buffer and linear-size run boundary list.

When the **entire array is already non-decreasing**, `r=1`, requiring only a scan and zero merges, hence O(n). When the **entire array is strictly decreasing**, one run is detected and reversed in O(n); the algorithm finishes right after. Equal-key records split a strictly descending run into separate segments so they are never mistakenly reversed; they still merge correctly and stably.

The O(n(1+log r)) bound relies here on **reasonably balanced round-based pairwise merging**, not an arbitrary merge policy. Repeatedly merging a huge run with a tiny run in an unfavorable order without a balancing policy can significantly increase total copied elements.

## 5. How Does TimSort Exploit Runs?

**TimSort** (also written **Timsort**) is an adaptive, stable sorting algorithm prominent in object-sorting libraries. It shares the intuition of **detecting natural runs and merging**, while adding techniques to perform well across diverse data shapes.

### 5.1. Detecting Ascending and Descending Runs

TimSort finds either a **non-decreasing** or **strictly** decreasing segment and reverses decreasing ones. By avoiding reversing sequences containing two equal keys, it preserves stability.

Record example:

```text
Input:          [(5,A), (4,B), (3,C), (3,D), (7,E)]
Descending run: [(5,A), (4,B), (3,C)] -> [(3,C), (4,B), (5,A)]
Next run:       [(3,D), (7,E)] kept as-is
Stable merge:   [(3,C), (3,D), (4,B), (5,A), (7,E)]
```

Record `(3,C)` still precedes `(3,D)`, matching the input order. Reversing a **non-increasing** run containing both key-`3` records would break stability.

### 5.2. minRun and Insertion Sort

An array full of runs of length 1–2 makes managing and merging tiny runs inefficient. TimSort picks a controlled minimum run length, commonly called **minRun**. For sufficiently large arrays, classic implementations typically choose `minRun` around **32–64** (depending on input size and implementation); tiny arrays may be handled differently.

If a natural run is shorter than intended, the algorithm **extends the run** by sorting adjacent elements into it, typically using **binary insertion sort**:

- Use binary search to find the insertion spot within the already sorted portion of the run.
- Shift elements to open the slot, thereby preserving stability.
- Finding the insertion spot can take O(log m) comparisons, **yet shifting can still move O(m) elements** per insertion. Do not claim binary insertion sort runs in O(n log n) total time just because it uses binary search.

This step is especially effective when runs are already nearly ordered or need only a few elements added to reach the target length.

### 5.3. Run Stack and Merge Policy

TimSort typically maintains consecutive runs on a **stack**, tracking each run's start and length. It does not necessarily merge adjacent pairs left-to-right in rounds like simplified natural merge sort. Instead, it checks **run-length balance invariants** to decide when to merge, avoiding lopsided merge chains.

Classic TimSort descriptions specify invariants over the lengths of the top three runs on the stack—conditions strong enough to prevent unbalanced merges. **Exact invariant rules and merge policies can differ across implementations and versions**, so do not treat one specific set of inequalities as a universal API contract for every TimSort.

Design principle to remember: **ordered runs are tracked in a stack structure, and merge timing is chosen deliberately**. That is the core difference from a simple "count runs then merge sequentially" loop.

### 5.4. Galloping: Searching and Copying in Blocks When Beneficial

In ordinary merging, each step compares the two run heads and copies one element. If one run repeatedly yields elements smaller than the other run's head, TimSort can switch into **galloping mode**: using exponential search to locate a boundary and copying an entire matching block at once rather than moving one element at a time.

For example, when one run contains many values smaller than the other run's head, galloping saves comparisons. Yet galloping has setup overhead and does not always beat one-by-one merging. Practical implementations tune activation thresholds dynamically based on data behavior.

Galloping **does not alter stability**: handling equal keys must follow the rule preserving original before/after order from the source runs.

### 5.5. Performance Properties of TimSort

Algorithmically, TimSort is designed for **O(n log n) worst-case time** and can run near **O(n)** on already ordered data. With merge buffers in common implementations, auxiliary memory can reach **O(n)** in the worst case. Stability remains an independent requirement from memory usage.

Java provides object-array sorting APIs such as `Arrays.sort(T[], Comparator)`, where **stability is an API guarantee**. Some JDK implementations use TimSort-family algorithms here, yet **never write code that depends on internal algorithm names, fixed `minRun` values, merge strategies, or galloping behavior of a particular JDK version**. Overloads for primitive arrays are a different case; for equal primitive values, stability is generally unobservable since no object identity tags exist.

## 6. Java 17+: A Runnable Stable Natural Merge Sort

The demonstration program below implements:

1. Detecting non-decreasing or **strictly** decreasing runs.
2. Reversing each strictly decreasing run.
3. Merging adjacent pairs of runs using a temporary buffer.
4. Repeating until a single run remains.

To observe stability, each element has an **integer key** and an **original label**. Comparisons use only the key; labels let us see whether equal-key elements stay in original order. `naturalMergeSort` returns the **initial** run count simply to inspect how well it exploits input structure; it still mutates the passed array in-place and uses O(n) auxiliary space.

Create file **`NaturalMergeDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class NaturalMergeDemo {
    record Item(int key, String label) {
        @Override
        public String toString() {
            return "(" + key + "," + label + ")";
        }
    }

    public static int naturalMergeSort(Item[] a) {
        Objects.requireNonNull(a, "array");
        int n = a.length;
        if (n == 0) {
            return 0;
        }

        // ends[j]: exclusive end index of the j-th run.
        int[] ends = new int[n];
        int runCount = 0;
        int start = 0;

        while (start < n) {
            int end = start + 1;

            if (end < n) {
                if (a[start].key() <= a[end].key()) {
                    while (end < n &&
                            a[end - 1].key() <= a[end].key()) {
                        end++;
                    }
                } else {
                    // Reverse only STRICTLY decreasing runs.
                    while (end < n &&
                            a[end - 1].key() > a[end].key()) {
                        end++;
                    }
                    reverse(a, start, end);
                }
            }

            ends[runCount++] = end;
            start = end;
        }

        int originalRuns = runCount;
        Item[] temp = new Item[n];

        while (runCount > 1) {
            int nextCount = 0;
            int from = 0;

            for (int j = 0; j < runCount; j += 2) {
                int mid = ends[j];

                if (j + 1 < runCount) {
                    int to = ends[j + 1];
                    merge(a, temp, from, mid, to);
                    ends[nextCount++] = to;
                    from = to;
                } else {
                    // Carry the unpaired final run to the next pass.
                    ends[nextCount++] = mid;
                    from = mid;
                }
            }

            runCount = nextCount;
        }

        return originalRuns;
    }

    private static void reverse(Item[] a, int from, int to) {
        int i = from;
        int j = to - 1;
        while (i < j) {
            Item temp = a[i];
            a[i] = a[j];
            a[j] = temp;
            i++;
            j--;
        }
    }

    private static void merge(Item[] a, Item[] temp,
                              int from, int mid, int to) {
        int i = from;
        int j = mid;
        int k = from;

        while (i < mid && j < to) {
            // Take from the left on tie to stay stable.
            if (a[i].key() <= a[j].key()) {
                temp[k++] = a[i++];
            } else {
                temp[k++] = a[j++];
            }
        }

        while (i < mid) {
            temp[k++] = a[i++];
        }
        while (j < to) {
            temp[k++] = a[j++];
        }

        System.arraycopy(temp, from, a, from, to - from);
    }

    public static void main(String[] args) {
        Item[] mixed = {
            new Item(5, "A"), new Item(4, "B"),
            new Item(3, "C"), new Item(3, "D"),
            new Item(7, "E"), new Item(6, "F"),
            new Item(2, "G"), new Item(2, "H"),
            new Item(8, "I")
        };
        System.out.println("runs=" + naturalMergeSort(mixed));
        System.out.println("sorted=" + Arrays.toString(mixed));

        Item[] ordered = {
            new Item(1, "X"), new Item(2, "Y"),
            new Item(2, "Z"), new Item(5, "W")
        };
        System.out.println("orderedRuns=" +
                naturalMergeSort(ordered));
        System.out.println("ordered=" + Arrays.toString(ordered));

        Item[] decreasing = {
            new Item(4, "P"), new Item(3, "Q"),
            new Item(2, "R"), new Item(1, "S")
        };
        System.out.println("descendingRuns=" +
                naturalMergeSort(decreasing));
        System.out.println("descending=" +
                Arrays.toString(decreasing));

        Item[] ties = {
            new Item(2, "A"), new Item(2, "B"),
            new Item(1, "C")
        };
        System.out.println("tieRuns=" +
                naturalMergeSort(ties));
        System.out.println("ties=" + Arrays.toString(ties));
    }
}
```

Compile and run with Java 17 or later:

```bash
javac NaturalMergeDemo.java
java NaturalMergeDemo
```

Output:

```text
runs=4
sorted=[(2,G), (2,H), (3,C), (3,D), (4,B), (5,A), (6,F), (7,E), (8,I)]
orderedRuns=1
ordered=[(1,X), (2,Y), (2,Z), (5,W)]
descendingRuns=1
descending=[(1,S), (2,R), (3,Q), (4,P)]
tieRuns=2
ties=[(1,C), (2,A), (2,B)]
```

**Reading the output:**

- `mixed` has four natural runs under these rules. The two key-`2` records keep `G` before `H`; the two key-`3` records keep `C` before `D`, showing that reversing strictly decreasing runs and merging do not break stability.
- `ordered` has one run, even with the two equal key-`2` records; the algorithm only scans and needs no merge passes.
- `decreasing` is one strictly decreasing run, reversed into ascending order upon detection.
- `ties=[(2,A),(2,B),(1,C)]` splits into two runs, then merges to `[(1,C),(2,A),(2,B)]`. Reversing a non-increasing run containing both `2`s would have wrongly flipped `A` and `B`.

`merge` **reads** from two sorted runs and **writes** to `temp`, preferring the left run on equal keys. After copying back to `a`, a merged run stays ordered for the next pass. In `naturalMergeSort`, `ends` records exclusive end indices; after each pass, endpoints are compacted in-place in the same array because `ends` entries already read left-to-right are no longer needed at their old slots.

**Input preconditions:** `a` must not be `null`, and elements in the array must be non-`null` `Item`s; the program does not handle `null` elements. Empty arrays are accepted and return 0 runs. `label` does not need to be unique to sort by key, yet distinct labels make stability checks easy to observe.

## 7. Natural Merge Sort vs. TimSort and Other Algorithms

| Algorithm / Variant | Detects Natural Runs? | Stable? | Best-Case | Worst-Case | Typical Auxiliary Space |
| --- | --- | --- | --- | --- | --- |
| **Basic bottom-up merge sort** | No, starts from fixed length | Yes if merge prefers left on ties | O(n log n) in fixed implementation | O(n log n) | O(n) with buffer |
| **Pairwise natural merge sort** | Yes | Yes if reversing only strictly descending and stable merge | O(n) when single run | O(n log n) | O(n) with buffer and bounds |
| **TimSort** | Yes | Yes | O(n) on favorable data | O(n log n) | Up to O(n) |
| **Insertion sort** (shift when key larger) | Exploits local order, no run list needed | Yes | O(n) | O(n²) | O(1) |
| **Standard heap sort** | No | No | O(n log n) | O(n log n) | O(1) with non-recursive array heap |

The table describes the **stated standard versions**. An algorithm may have variants with different stability, memory mechanisms, and optimizations. In particular, **TimSort is not pairwise natural merge sort**: it adds `minRun`, insertion sort to extend short runs, a run-stack merge policy, and galloping.

Practical considerations:

- **Stability:** essential when multi-key sorting via passes or keeping prior order among equal-key records.
- **Adaptivity:** beneficial on ascending, strictly descending, or long-run arrays.
- **Memory:** buffer-based merges require more space than in-place heapsort or insertion sort.
- **Comparison and copy cost:** with large records or expensive comparators, each comparison can be costly; galloping and merge policies can affect throughput.
- **API contract:** when using libraries, rely on stability guarantees and sorted output rather than internal details like `minRun` thresholds.

## 8. Common Mistakes

1. **Detecting descending runs with `>=` and reversing:** reversing two equal-key records can break stability. Reversed runs must be **strictly** descending.
2. **Picking the right element on equal keys during merge:** alters original order of equal-key elements across the two runs.
3. **Confusing "an array has runs" with "the array is sorted":** each run is ordered only **internally**, not globally across the array.
4. **Merging arbitrary runs without regard to arrival order:** merge **adjacent** runs and preserve source order when stability is required.
5. **Treating initial run count as total cost:** a merge still processes all elements in the merged span; sum work across passes.
6. **Assuming every natural merge sort is guaranteed O(n log r):** this bound requires a controlled merge policy; prolonged unbalanced merging can perform worse.
7. **Saying binary insertion sort takes O(n log n) time because of binary search:** finding the slot takes fewer comparisons, yet **shifting elements still takes linear time**.
8. **Assuming a fixed `minRun` across every TimSort:** values and usage vary by input size, version, and implementation.
9. **Assuming galloping is always faster than normal merging:** on heavily interleaved data, search and mode-switch overhead may not pay off.
10. **Claiming simple natural merge sort is TimSort:** it lacks run-stack policies, `minRun`, and galloping.
11. **Forgetting the auxiliary buffer:** merge sort using an O(n) temporary array is not O(1) in-place.
12. **Not distinguishing comparison order from identity:** with duplicate keys, labels or original indices are needed to test stability.
13. **Analyzing complexity solely in terms of `n`:** to see adaptivity, consider run count `r` and run-length distribution as well.
14. **Relying on a specific algorithm inside `Arrays.sort`:** the API guarantees behavior; internal algorithm names and optimizations can change.

## 9. Self-Check and Solutions

**Question 1.** What are the natural non-decreasing runs in `[1,3,5,2,4,6,7]`? **Answer:** `[1,3,5]` and `[2,4,6,7]`. Merging them produces `[1,2,3,4,5,6,7]`.

**Question 2.** Why must `[(3,A),(3,B),(2,C)]` not be reversed as one descending run if stability is required? **Answer:** the segment contains two equal `3` keys; reversing it places `B` before `A`. Reverse only **strictly descending** runs.

**Question 3.** Given two runs `[(1,A),(3,B)]` and `[(3,C),(4,D)]`, in what order do the key-`3` records appear after a stable merge? **Answer:** `(3,B)` then `(3,C)`, because the left-run record came earlier originally and merging picks left on ties.

**Question 4.** If `n=1000` and there is only `r=1` natural run, what is the complexity of pairwise natural merge sort? **Answer:** O(n) to scan/detect, with no merge passes needed. It is not O(n log n) for this input.

**Question 5.** If there are `r=8` runs and each pass merges pairs, at most how many passes remain to reach one run? **Answer:** three passes: `8→4→2→1`; per-pass cost still depends on total lengths of merged runs.

**Question 6.** Why can TimSort handle nearly sorted data better than fixed-split merge sort? **Answer:** it detects existing runs, extends short runs when appropriate, schedules merges cleanly, and can gallop when one run wins repeatedly.

**Question 7.** Binary insertion sort in TimSort uses binary search; does array insertion take O(log n) time? **Answer:** no. Finding the position takes O(log n) **comparisons**, yet shifting elements can still take O(n) time per insertion.

**Question 8.** A custom function sorts records by key, and equal-key records end up with swapped labels; is it stable? **Answer:** no, even if keys are ascending. Stability is judged by the relative order of equal-key elements.

**Question 9.** Which Java library call guarantees stability for an object array with a comparator? **Answer:** `Arrays.sort(array, comparator)`. Rely on the **API's stability guarantee**, not a specific `minRun` implementation.

**Question 10.** When two initial runs have the last element of the left run equal to the first element of the right run, why can they merge without swapping equal elements? **Answer:** with `leftKey ≤ rightKey`, the combined span may already form a non-decreasing run; even if merged stably, the left-on-tie rule keeps order intact. Detecting and skipping unnecessary merges is an extra optimization.

## 10. Checklist for Choosing and Implementing Run-Based Sorts

Before choosing natural merge sort, TimSort, or another sort, check:

1. **Does the data have many ascending/descending segments?** Consider already-sorted cases and long non-decreasing runs.
2. **Is stability needed?** Define the comparator and test with equal-key records carrying distinct labels.
3. **How is run direction detected?** Ascending runs allow `≤`, while descending runs to reverse must use strict `>`.
4. **Is the merge policy controlled?** Round-based pairwise merging is easy to prove; TimSort uses a run stack and balance merge conditions.
5. **What auxiliary memory is allowed?** An O(n) merge buffer differs from O(1) in-place sorting.
6. **Is correctness proved?** Each run is ordered, merging is stable, runs partition the array, and run count shrinks to one.
7. **Does cost analysis account for adaptivity?** Beyond `n`, inspect `r` and run-length distribution.
8. **Are edge cases tested?** Empty, singleton, sorted, strictly decreasing, all equal, heavy duplicates, many short runs, and large `n`.

**Remember:** natural merge sort starts from **pre-ordered segments** instead of treating every element as completely unsorted. TimSort builds on that idea with smart choices about **run length**, **when to merge**, and **how to merge**. Both rely on the tie-breaking stability rule and the invariant "each run is ordered" to produce a correct result.