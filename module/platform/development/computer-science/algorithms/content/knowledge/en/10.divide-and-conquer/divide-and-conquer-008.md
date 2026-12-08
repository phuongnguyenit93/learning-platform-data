# Choosing Balanced Splits and the Impact of Size Skew

## 1. Scope: "Divide and Conquer" Does Not Mean "Split in Half"

**Divide and conquer** solves a large problem by breaking it into smaller subproblems, solving them, and combining their results. Examples: merge sort splits an array into two halves, quicksort partitions around a pivot, binary search continues into only one half, and quickselect continues into only the partition containing the target rank.

When analyzing an algorithm, distinguish three quantities:

1. **Split ratio:** what sizes are the parts produced from an input of size `n`?
2. **Number of branches actually solved:** do we process both parts, or only one?
3. **Work outside recursion:** does choosing a split point, partitioning, merging, or combining take `O(1)`, `O(n)`, or another function?

Changing any one of these three factors can change the complexity even when the recursion tree looks similar. Thus there is no universal rule that "balanced means `O(n log n)`" or "skewed means `O(n²)`".

**Three split shapes to distinguish:**
- **Near-balanced:** two parts of size roughly `n / 2`.
- **Constant-ratio skew:** e.g., `1:3`, with sizes roughly `n / 4` and `3n / 4`. The largest branch still shrinks by a **constant factor** strictly less than `1` at every step.
- **Degenerate:** one part has size `O(1)` and the other roughly `n − O(1)`; e.g., peeling off 1 element and recursing on `n − 1` elements. The large branch shrinks very slowly.

Both `1:3` and `1:(n − 1)` splits are "uneven", yet they can lead to completely different complexities.

## 2. Write the Correct Recurrence Before Judging Balance

Suppose an algorithm creates **two subproblems and solves both**. With sizes `a` and `n − a`, one model is:

\[
T(n)=T(a)+T(n-a)+M(n),\qquad 1\le a<n,
\]

where \(M(n)\) is the split/combine work at the current node.

Quicksort has an important detail: after partitioning, the pivot sits in its final spot and is **excluded from both recursive slices**. If the left side has `a` elements, the right side has `n − 1 − a` elements. The recurrence is:

\[
T(n)=T(a)+T(n-1-a)+\Theta(n),\quad 0\le a<n.
\]

Tracking `n − 1` explicitly keeps element counts and depth exact; asymptotically, omitting one pivot usually does not change the growth rate.

By contrast, **binary search and quickselect recurse on only one branch**, so their recurrence takes the form:

\[
T(n)=T(m)+M(n),
\]

where `m` is the size of the single branch actually solved. Never write a two-branch recurrence simply because the initial step divides the problem into two regions.

**Base case:** `n = 0` or `n = 1` usually terminates recursion. If the code fails to shrink problem size or omits a base case, recursion can loop infinitely regardless of intended split ratios.

## 3. Two Branches with Linear Work: Comparing Three Split Ratios

Consider problems whose split/merge work on size `n` costs \(\Theta(n)\), such as mergesort's merge or quicksort's partition.

### 3.1. Near 1:1 Balance

Taking `n` as a power of 2 for clarity:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=\Theta(1).
\]

At every recursion level, the total size of active slices is at most `n`. The top level costs `cn`; the next has two slices of `n/2` totaling `cn`; the next has four slices of `n/4` totaling `cn`.

The number of levels down to size 1 is roughly \(\log_2 n\). Hence:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Maximum branch depth is \(\Theta(\log n)\). Integer rounding for odd `n` does not alter the bound. Note that this result relies on **solving both branches** and **linear per-node work**, not merely on halving.

### 3.2. Fixed-Ratio 1:3 Skew

Let \(\alpha\) be a constant between `0` and `1/2`, independent of `n`. The two parts have sizes roughly \(\alpha n\) and \((1-\alpha)n\). With \(\alpha = 1/4\), the ratio is `1:3`:

\[
T(n)=T(\alpha n)+T((1-\alpha)n)+cn.
\]

The largest branch at each level shrinks to about \((1-\alpha)n\). After `h` levels, its size is roughly \(n(1-\alpha)^h\). Since \(1-\alpha < 1\) is constant, tree height remains `O(log n)`.

Each level uses at most `O(n)` work. Meanwhile, because both ratios are bounded away from `0` and `1` and each node costs \(\Theta(\text{node size})\), there are \(\Omega(\log n)\) levels that remain full enough to contribute \(\Omega(n\log n)\) total work. Conclusion:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

**Key takeaway:** a `1:3` skew does **not** automatically degrade the algorithm to `O(n²)`. Although it shares the same asymptotic order as halving, the larger branch goes deeper, which can increase constant factors, lengthen the critical path, and create load imbalance across parallel workers.

The phrase "constant ratio" is essential. If the smaller fraction shrinks toward `0` as `n` grows, \(\Theta(n\log n)\) no longer holds automatically.

### 3.3. Degenerate 1:(n − 1) Split

If every step removes only one element, leaving `n − 1` in the large branch, and partitioning/merging costs `cn`:

\[
T(n)=T(n-1)+cn+\Theta(1).
\]

Expanding yields \(cn + c(n-1) + \cdots + 2c\), meaning:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

Depth can reach \(\Theta(n)\). In quicksort, this happens when the pivot is repeatedly the minimum or maximum of the current slice, leaving one side empty and the other with `n − 1` elements.

| Split Shape (2 Branches, `Θ(n)` Work per Node) | Largest Branch | Depth | Total Time |
|---|---|---|---|
| Near `1:1` | ~`n/2` | `Θ(log n)` | `Θ(n log n)` |
| Fixed `1:3` ratio | ~`3n/4` | `Θ(log n)`, higher constant | `Θ(n log n)` |
| Near `1:(n − 1)` | `n − 1` | `Θ(n)` | `Θ(n²)` |

This table applies to **two-branch models with `Θ(n)` work per node**. Do not carry its conclusions blindly to single-branch recurrences or different per-node costs.

## 4. Solving Only One Branch: Binary Search and Quickselect

### 4.1. Binary Search

Binary search on a sorted sequence compares against the middle element and continues only into the region that can still hold the key. Each step does `Θ(1)` work outside recursion.

- Balanced split: \(T(n)=T(\lfloor n/2\rfloor)+\Theta(1)=\Theta(\log n)\).
- Eliminating only one element per step: \(T(n)=T(n-1)+\Theta(1)=\Theta(n)\).

That is why the **middle** position suits binary search: the surviving branch has size at most roughly `n/2`. In Java, for valid non-negative indices, computing the midpoint as **`left + (right − left) / 2`** prevents overflow from `left + right`.

### 4.2. Quickselect

Quickselect finds the `k`-th ranked element by partitioning around a pivot and continuing on only the **one** side containing the target rank. Each partition takes `Θ(n)` work relative to slice length.

- Good splits every step: \(T(n)=T(n/2)+cn=\Theta(n)\) since `n + n/2 + n/4 + ... = O(n)`.
- Repeated degenerate splits: \(T(n)=T(n-1)+cn=\Theta(n^2)\).

Randomized-pivot quickselect has linear **expected** time in the standard model, yet still has `Θ(n²)` worst-case time. Always distinguish "expected" from "guaranteed on every input".

### 4.3. Two Branches with Only `O(1)` Work per Node

Suppose a procedure solves both branches with `Θ(1)` work outside recursive calls, constant work at leaves, and every split produces two non-empty branches. The tree has `Θ(n)` leaves and nodes, so total time is `Θ(n)` for both balanced and skewed splits. Even so, **depth** can still change from `Θ(log n)` to `Θ(n)`.

This shows a skewed tree does not by itself mean worse asymptotic runtime; you must inspect **per-node cost**.

## 5. Quicksort: Pivot Rank Determines Balance

Quicksort selects a pivot, partitions so the pivot reaches its final sorted index, and recurses on the two remaining slices.

**Balance is determined by the sizes of both sides *after partitioning*, not by the physical index where the pivot was picked.** Picking the middle index of the array does not mean its value is near the median; it can still be the minimum or maximum.

- Pivot ranked near the middle: both sides are near `n/2`, giving roughly `log n` partitions along any root-to-leaf path.
- Pivot always an extremum: one side has `n − 1` and the other is empty, producing \(\Theta(n^2)\) total partitioning work.
- Many values equal to pivot: if a two-way partition uses `<= pivot`, equal elements can all pile onto one side, causing degeneracy even on unsorted inputs.

**Pivot selection strategies:**

| Strategy | Benefit | What Must Not Be Assumed |
|---|---|---|
| First/last element pivot | Very simple to implement | Does not avoid already-sorted inputs |
| Middle-index pivot | Avoids a few common patterns | Does not guarantee value is near median |
| Median-of-three (first, middle, last) | Often improves practical inputs | Does not guarantee balance in the worst case |
| Randomized pivot | Breaks dependence on fixed input order; expected `O(n log n)` | Worst case remains `O(n²)` |
| Three-way partition (`<`, `=`, `>`) | Isolates equal-to-pivot group, helpful with many duplicates | Does not automatically balance all splits |
| Introsort | Switches strategy if depth exceeds threshold to guarantee worst-case bound | More complex than textbook quicksort |

**Standard mergesort** differs from quicksort in splitting by index near `n/2` **independent of element values**. Whether the array starts ascending, descending, or random, the two subproblems remain nearly equal; linear merging gives `Θ(n log n)`. Standard buffered mergesort requires `O(n)` auxiliary buffer space in addition to `O(log n)` stack.

## 6. Java 17+ Example: Same Values, Two Recursion Tree Shapes

We use **Lomuto quicksort with the last element as pivot** to observe comparison counts. One input is deliberately ordered so the last element is the **median of every slice at every level**; another is already sorted ascending, making the last element repeatedly the maximum.

- **Balanced input:** `[1, 3, 2, 6, 7, 5, 4]`. Initial pivot is `4`; after partitioning, both sides have length `3`. The left side has pivot `2` and the right side has pivot `6`, each splitting into two length-1 slices.
- **Skewed input:** `[1, 2, 3, 4, 5, 6, 7]`. Pivots are `7`, then `6`, then `5`..., peeling off only one element at a time.
- **All equal input:** `[5, 5, 5, 5]`. Lomuto partition below uses `<= pivot`, so equal elements pile onto the left side; the algorithm remains correct yet splits degenerately.

Counters record only **checks of `a[j] <= pivot`**, the number of partitions on slices of length ≥ 2, and the **deepest partition level** starting from 1. Empty or single-element base calls do not increment `deepestPartitionLevel`.

Save as **`BalancedSplitQuickSortDemo.java`**:

~~~java
import java.util.Arrays;

public final class BalancedSplitQuickSortDemo {
    private BalancedSplitQuickSortDemo() {
    }

    static final class Stats {
        long comparisons;
        int partitions;
        int deepestPartitionLevel;
    }

    private static void swap(int[] a, int i, int j) {
        int old = a[i];
        a[i] = a[j];
        a[j] = old;
    }

    // Lomuto partition: pivot is the last element of the slice.
    private static int partition(int[] a, int left, int right,
                                 Stats stats) {
        int pivot = a[right];
        int nextSmall = left;

        for (int j = left; j < right; j++) {
            stats.comparisons++;
            if (a[j] <= pivot) {
                swap(a, nextSmall, j);
                nextSmall++;
            }
        }

        swap(a, nextSmall, right);
        return nextSmall;
    }

    private static void quickSort(int[] a, int left, int right,
                                  int level, Stats stats) {
        if (left >= right) {
            return;
        }

        stats.partitions++;
        stats.deepestPartitionLevel =
                Math.max(stats.deepestPartitionLevel, level);

        int p = partition(a, left, right, stats);
        quickSort(a, left, p - 1, level + 1, stats);
        quickSort(a, p + 1, right, level + 1, stats);
    }

    private static void run(String label, int[] values) {
        Stats stats = new Stats();
        quickSort(values, 0, values.length - 1, 1, stats);
        System.out.println(label + ": " + Arrays.toString(values)
                + " | comparisons=" + stats.comparisons
                + ", partitions=" + stats.partitions
                + ", deepestPartitionLevel="
                + stats.deepestPartitionLevel);
    }

    public static void main(String[] args) {
        run("Balanced", new int[] {1, 3, 2, 6, 7, 5, 4});
        run("Skewed", new int[] {1, 2, 3, 4, 5, 6, 7});
        run("All equal", new int[] {5, 5, 5, 5});
        run("Empty", new int[] {});
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac BalancedSplitQuickSortDemo.java
java BalancedSplitQuickSortDemo
~~~

Stdout:

~~~text
Balanced: [1, 2, 3, 4, 5, 6, 7] | comparisons=10, partitions=3, deepestPartitionLevel=2
Skewed: [1, 2, 3, 4, 5, 6, 7] | comparisons=21, partitions=6, deepestPartitionLevel=6
All equal: [5, 5, 5, 5] | comparisons=6, partitions=3, deepestPartitionLevel=3
Empty: [] | comparisons=0, partitions=0, deepestPartitionLevel=0
~~~

**Explanation of each case:**
- Balanced: length-7 slice uses `6` comparisons; the two length-3 slices use `2` each. Total is **`6 + 2 + 2 = 10`**. Three partitions across two partition levels.
- Skewed: partitioned slices have lengths `7, 6, 5, 4, 3, 2`, giving `6 + 5 + 4 + 3 + 2 + 1 =` **`21`** comparisons, six partitions across six levels.
- All equal: partitioned slices have lengths `4, 3, 2`, giving `3 + 2 + 1 =` **`6`** comparisons.
- Empty: base case triggers immediately; zero partitions and zero comparisons.

Both Balanced and Skewed produce `[1, 2, 3, 4, 5, 6, 7]`; the difference lies in **recursion tree shape and total work**. This is a small controlled trace, not proof that random data is always balanced.

**Program limitation:** this version intentionally uses the last element as pivot and two-way recursion to expose degeneracy. On large adversarial inputs, stack depth can reach `O(n)` and throw `StackOverflowError`; use this code for demonstration rather than as a default on huge inputs.

## 7. Balance Also Affects Stack Space and the Critical Path

### 7.1. Stack Depth Differs from Total Time

A recursive call pushes a stack frame holding parameters, local variables, and the return address. In two-branch recursive quicksort:

- A near-balanced tree has `O(log n)` depth.
- A degenerate tree has `O(n)` depth.

Runtime and stack space must be analyzed separately. A tree with `Θ(n)` total work can still be `n` levels deep, while halving mergesort has `O(log n)` stack depth yet needs an `O(n)` merge buffer.

### 7.2. Recurse on the Smaller Branch, Loop on the Larger Branch

In quicksort, you can **recurse only on the smaller branch** while handling the **larger branch with a loop**. Every *true recursive call* then enters a slice with at most half the elements, guaranteeing **`O(log n)`** stack frames even when a pivot leaves `n − 1` on one side.

However, if pivots keep picking extrema, total partitioning work remains `Θ(n²)`. Restructuring recursion **fixes stack space, not runtime**.

### 7.3. Parallel Execution

When two independent branches can run in parallel, near-equal splits usually balance load better. One tiny branch and one huge branch leave one worker idle while the other works much longer.

Yet balance by **element count** does not guarantee balance by **actual work**: one branch may hold harder elements, denser graph edges, or costlier checks. Parallel algorithms must account for task creation, synchronization, merging, resource limits, and the critical path—not merely element counts.

## 8. Choosing Splits During Algorithm Design

Before implementing a divide-and-conquer algorithm:

1. **Define the size metric:** is `n` elements, edges, area, or another cost-driving measure?
2. **Write the recurrence for branches actually solved:** one branch or two, and how big is each?
3. **Isolate non-recursive work:** is it `O(1)`, `Θ(n)`, or a more complex merge/partition step?
4. **Ask if the split ratio is guaranteed:** random pivots give expected guarantees, whereas index splitting like mergesort enforces near `1:1` by design.
5. **Plan for duplicate keys:** three-way partitioning can outperform two-way partitioning when duplicates abound.
6. **Check stack depth and auxiliary space:** never assume "in-place sort" implies `O(1)` stack.
7. **Separate correctness from optimality:** a skewed split can still sort accurately while doing far more work.
8. **Consider parallelism:** balanced parts aid load distribution, without ignoring overhead.

**When benchmarking**, measure across ascending, descending, random, reversed, nearly sorted, all-equal, and duplicate-heavy arrays. Record post-partition side sizes, comparison counts, maximum depth, and runtime. Never judge a pivot policy from one favorable random array.

### Summary Comparison Across Standard Algorithms

| Problem | Branches Solved | Work at Node | Effect of Splitting |
|---|---|---|---|
| Mergesort | Two | `Θ(n)` to merge | Index near-halving yields `Θ(n log n)` |
| Quicksort | Two excluding pivot | `Θ(n)` to partition | Balanced `Θ(n log n)`, degenerate `Θ(n²)` |
| Binary search | One | `Θ(1)` | Halving gives `Θ(log n)`; decrementing by 1 gives `Θ(n)` |
| Quickselect | One | `Θ(n)` | Halving gives `Θ(n)`; degenerate gives `Θ(n²)` |
| Two branches with `Θ(1)` node and leaf work | Two | `Θ(1)` | Total can remain `Θ(n)` even across varying depths |

## 9. Common Mistakes

1. **Equating all skew with `n − 1`:** fixed `1:3` skew still has logarithmic depth, completely unlike `1:(n − 1)`.
2. **Judging complexity from tree height alone:** you must sum the work across all nodes at every level.
3. **Ignoring single-branch recursion:** binary search and quickselect do not share mergesort's recurrence.
4. **Forgetting the excluded pivot in quicksort's recurrence:** the two remaining slices contain `n − 1` elements combined.
5. **Assuming the middle index holds the median value:** position does not equal rank.
6. **Believing random pivots can never degenerate:** bad splits remain possible; the guarantee is expected, not per-run.
7. **Believing median-of-three guarantees `O(n log n)` worst-case:** it is only a heuristic.
8. **Forgetting all-equal inputs:** Lomuto with `<=` can repeatedly create an `n − 1` branch.
9. **Ignoring empty arrays, singletons, and rounding:** easily causes non-terminating recursion.
10. **Equating stack depth with total auxiliary memory:** mergesort has an `O(n)` buffer; quicksort's stack depends on skew.
11. **Thinking stack optimization automatically optimizes time:** small-branch recursion bounds stack only; poor pivots still yield `O(n)` partition levels.
12. **Comparing algorithms solely by Big-O:** identical `Θ(n log n)` bounds still differ in constants, cache behavior, allocations, and parallelism.

## 10. Self-Check Questions

**Question 1.** With two branches doing `Θ(n)` work per node, do a `1:1` split and a fixed `1:3` split differ in asymptotic time order?

**Answer:** No. Both are `Θ(n log n)`. A `1:3` split creates deeper branches and may increase constants, yet the largest branch still shrinks by a constant factor `< 1` per step.

**Question 2.** Why does quicksort with repeated extremum pivots take `Θ(n²)` time?

**Answer:** After each `Θ(n)` partition pass, only one pivot is eliminated; the remaining slice has length `n − 1`. Summing `n + (n − 1) + ... + 2` gives `Θ(n²)`.

**Question 3.** What do \(T(n)=T(n/2)+\Theta(1)\) and \(T(n)=T(n/2)+\Theta(n)\) solve to?

**Answer:** The first solves to `Θ(log n)`, like binary search. The second solves to `Θ(n)`, like quickselect when the chosen branch keeps shrinking roughly by half.

**Question 4.** Why do the two arrays containing `1..7` in the Java demo perform `10` and `21` comparisons respectively?

**Answer:** `[1, 3, 2, 6, 7, 5, 4]` makes the last element the median in all three partitioned slices, totaling `6 + 2 + 2 = 10`. `[1, 2, 3, 4, 5, 6, 7]` always picks the maximum, totaling `6 + 5 + 4 + 3 + 2 + 1 = 21`.

**Question 5.** If quicksort recurses on the smaller branch and loops on the larger branch, does that guarantee `O(n log n)` time?

**Answer:** No. That change guarantees `O(log n)` stack frames, yet with degenerate pivots total partitioning work can still be `Θ(n²)`.

**Question 6.** When is a near `1:1` split by element count insufficient to balance parallel load?

**Answer:** When per-element work is uneven, or when I/O, partitioning, synchronization, and merging costs differ. Estimate **actual work**, not just element counts.

**Key takeaway:** To assess a split's impact, write down the exact **size ratio**, **number of branches actually solved**, and **per-step work**. Balanced splits reduce depth and improve performance, yet constant-ratio skew is not degeneracy; shrinking the large branch by only one element per pass is the classic cause of quadratic runtime when each pass costs `Θ(n)`.
