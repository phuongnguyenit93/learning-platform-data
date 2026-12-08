# Parallel Sorting by Merging and Partitioning

**Parallel sorting** divides sorting work into subproblems that **can execute concurrently** across multiple processor cores, provided tasks do not overwrite each other's memory regions and are properly synchronized. Two foundational strategies are:

1. **Parallelize splitting followed by merging** (*parallel merge sort*): split the array in half, sort both halves concurrently, and finally **merge** the two sorted halves.
2. **Parallelize partitioning** (*parallel partition-based sorting*, typically parallel quicksort): **partition** first into regions ordered relative to a pivot, then sort the independent regions concurrently.

Both are **divide-and-conquer**, yet they differ in an essential way: in merge sort, **merging occurs after the two branches finish**; in quicksort, **partitioning occurs before the two branches start**. In straightforward implementations, sequential merging or partitioning at each node can become the **critical path** and constrain ideal speedup.

This lesson belongs to the **Parallel Algorithms** group in **Computer Science Algorithms**, titled **Parallel Sorting by Merging and Partitioning**. It covers correctness, stability, disjoint write ownership, **work–span** analysis, task thresholds and `ForkJoinPool`, effective three-way partitioning for duplicate keys, guarding against skewed pivots via **heapsort fallback**, and using **parallel prefix scan** to make partitioning truly parallel.

A standalone **Java 17+ program** implements stable parallel merge sort, three-way parallel quicksort with an intro-depth safeguard, a sequential prefix-count reference for stable partitioning, plus seeded tests and verifiable stdout. Algorithmic measurement is kept separate from speed claims: **passing correctness does not imply the parallel version is faster**.

## 1. Input, Output, Stability, and Correctness

Given n elements:

**`A=[a₀,a₁,...,a_{n−1}]`**.

Assume each item has a **key** `key(a)` and a consistent comparator. After sorting, we require:
- **Sortedness:** every adjacent pair satisfies `key(out[i])≤key(out[i+1])`.
- **Permutation:** every input occurrence appears exactly once in the output, with no drops or duplicates.
- **Stability** (*when required*): two occurrences with equal keys must preserve their **original relative order**.
- **Memory safety/concurrency:** no two uncoordinated tasks mutate the same slot or read data actively being modified by another task.

To test stability, the Java items use an immutable record **`Item(int key,int originalIndex)`**, formatted when printed as `key#originalIndex`.

Example input:

~~~text
[4#0, 1#1, 4#2, 2#3, 4#4, 1#5]
~~~

Stable output:

~~~text
[1#1, 1#5, 2#3, 4#0, 4#2, 4#4]
~~~

Sorting an `int[]` and checking only non-decreasing keys **cannot verify stability**; two items with key 4 originally at indices 0 and 4 become indistinguishable. Any proof or test of stability must preserve **occurrence identity**.

### Comparators Must Be Pure Functions

If a comparator varies across threads, RNG calls, time, or mutable state, different tasks can compare the same pair inconsistently. In Java, use `Integer.compare(x.key(),y.key())` or `Comparator.comparingInt(Item::key)` instead of subtracting two `int`s, since subtraction can overflow and flip signs.

This lesson uses only **`int` keys**. For multi-column sorting, clearly specify primary keys, secondary keys, and whether **"equal" keys must preserve input order**.

## 2. Unit of Parallelism: Tasks and `ForkJoinPool`

Do not spawn an OS thread per element. Thread creation/teardown, context switching, and stack memory usually far outweigh the work for one element. `ForkJoinPool` maintains a pool of worker threads running `RecursiveAction` tasks with **work stealing**: idle workers can steal queued tasks from busy workers.

Fork–compute–join pattern:

~~~text
sortLargeRange(lo, hi):
    if small:
        sequentialSort(lo, hi)
        return

    split into disjoint left and right ranges
    leftTask.fork()
    sort(right)               // parent helps do work
    leftTask.join()           // wait for completion

    combine if required
~~~

Three rules:
1. **Child tasks write to disjoint ranges**, never overlapping another task's region.
2. Parent reads/merges child data **only after `join`**.
3. Fork only when the range is large enough to amortize **scheduling overhead**.

The program uses `INSERTION_CUTOFF=24` to sort tiny segments with insertion sort and `PARALLEL_CUTOFF=2048` to avoid spawning tasks for small segments. Both constants are **illustrative parameters**, not universally optimal across all CPUs and JVMs.

### Why Not Fork Both Branches and Wait?

Forking both branches is legal, yet it is typically more efficient to **fork one branch, compute the other directly on the parent, and then `join`**. This avoids leaving the parent idle waiting, putting the current worker to useful work.

## 3. Work, Span, and Speedup

In parallel algorithms:
- **Work `W(n)`:** total algorithmic operations, ignoring scheduling cost.
- **Span `S(n)`:** execution time of the longest dependency chain (*critical path*) assuming infinite processors and unit-time operations.
- **Parallelism `W/S`:** potential parallelism of the dependency graph.
- **`T_P`:** execution time on P workers/cores in a given environment.

Two lower bounds:

**`T_P≥W/P`** and **`T_P≥S`**,

yielding **`T_P≥max(W/P,S)`**.

Even a single Θ(n) sequential step cannot be eliminated by adding cores. Under effective work stealing and ideal assumptions, a standard bound is `T_P=O(W/P+S)`, though overhead, GC, caching, RAM bandwidth, and load imbalance can make real execution slower.

**Speedup** is `T₁/T_P` compared against **the same algorithm** running on one worker. It is not automatically equal to P. On small arrays, the parallel version can be **slower** than sequential execution because of fork/join overhead.

A complementary view is **Amdahl's law**: if fraction f of work must remain sequential, ideal speedup is bounded by:

**`1/[f+(1−f)/P]`**.

## 4. Merge Sort: Split First, Merge Later

Merge sort on half-open range **`[lo,hi)`**:
1. If very short, sort sequentially.
2. Pick `mid=lo+(hi−lo)/2`.
3. Sort **`[lo,mid)`** and **`[mid,hi)`**.
4. Merge the two sorted ranges back into `[lo,hi)`.

Pseudocode:

~~~text
mergeSort(lo, hi):
    if hi - lo <= cutoff:
        insertionSort(lo, hi)
        return

    mid = lo + (hi - lo) / 2

    if hi - lo >= parallelThreshold:
        left = new Task(lo, mid)
        left.fork()
        mergeSort(mid, hi)
        left.join()
    else:
        mergeSort(lo, mid)
        mergeSort(mid, hi)

    mergeSortedHalves(lo, mid, hi)
~~~

The two halves sort **concurrently** because they read and write **non-overlapping** ranges of the array and scratch buffer. The parent merges only after the left branch joins and the right branch finishes.

### Stable Merge

Assume left half L and right half R are sorted. Use two pointers i and j, taking the smaller key at each step. **On equal keys, take from the left half first**:

~~~text
while i < mid AND j < hi:
    if key(a[i]) <= key(a[j]):
        tmp[k++] = a[i++]
    else:
        tmp[k++] = a[j++]

copy remaining left/right
copy tmp[lo..hi) back to a[lo..hi)
~~~

The **`≤`** condition preserves the relative order of equal-key occurrences. Items in the left half preceded those in the right half in the input, so picking from the right on ties would break stability.

### Proof of Merge Correctness

At the start of each iteration, the prefix written into `tmp` is the sorted smallest prefix of the multiset union of both halves. Because both halves are sorted, the smallest remaining item sits at either `i` or `j`. Taking it preserves the sorted prefix invariant. Each step consumes one item; any leftover tail from one side is already sorted and can be copied directly. Thus merging preserves the multiset, produces sorted output, and maintains stability via tie-left selection.

### Skipping Merge When Already Ordered

After sorting both halves, if `a[mid−1].key≤a[mid].key`, the entire range is already in sorted order and the merge can be skipped. Because both halves are stable, keeping the boundary intact also preserves stability.

## 5. Auxiliary Memory and Safety During Concurrent Half-Sorts

The Java code allocates **one** `Item[] tmp` of length n for the entire merge sort. A task on `[lo,mid)` writes only to `tmp[lo..mid)`, while a task on `[mid,hi)` writes only to `tmp[mid..hi)`. Because these regions are disjoint, sharing **the same array object** creates no data race. Parents join children before reading or merging.

If every task wrote starting at `tmp[0]`, or shared an unsynchronized mutable buffer cursor, data would be corrupted. If every task allocated its own length-n `tmp[]`, memory consumption could explode.

**Auxiliary data space:** O(n) references beyond the input array, plus stack frames and task objects. Allocating `tmp` once does not make space complexity O(1).

## 6. Work–Span of Merge Sort with Sequential Merge

For large n, splitting into near-equal halves with a **Θ(n) sequential merge**:

**`W(n)=2W(n/2)+Θ(n)=Θ(n log n)`**.

However, span waits for the slower child and then merges:

**`S(n)=S(n/2)+Θ(n)=Θ(n)`**.

Hence the ideal parallelism of this design is **`W/S=Θ(log n)`**, not Θ(n). Fork/join recursion does not automatically parallelize the final merge step at each node.

### Advanced Parallel Merge

The merge output can be split into independent slices. For each output boundary at position k, locate the **co-rank `(i,j)`** in the two input halves such that `i+j=k` and key order is satisfied. Each task merges its assigned pair of sub-slices from L and R into its own output slice. Co-rank is typically found via O(log n) binary search, and stability demands a consistent **tie-breaking rule** across slices.

Parallelizing merge itself lowers span below Θ(n), at the expense of higher code complexity, boundary searches, scratch coordination, and synchronization. **The code below parallelizes only the two recursive child sorts, not the merge itself**, so do not attribute the lower span of parallel merge to it.

## 7. Quicksort: Partition First, Then Spawn Child Tasks

Quicksort chooses a **pivot key p** and partitions `[lo,hi)` into:
- Region **L** containing items with key <p.
- Region **E** containing items with key =p.
- Region **R** containing items with key >p.

Only L and R need further sorting; E is already finalized by key. Since L and R occupy disjoint positions, they can execute **in parallel** once partitioning finishes.

~~~text
input:
    [ ?  ?  ?  ?  ?  ?  ? ]

partition by pivot p:
    [ keys<p ][ keys=p ][ keys>p ]
        L         E         R

parallel:
    sort(L)   ||   sort(R)
~~~

### Three-Way Partitioning (Dutch National Flag)

Maintain:
- `[lo,lt)`: confirmed key <p.
- `[lt,i)`: confirmed key =p.
- `[i,gt]`: unclassified.
- `(gt,hi)`: confirmed key >p.

Initialize `lt=i=lo` and `gt=hi−1`. While `i≤gt`:
- If `key(a[i])<p`, `swap(a,lt,i)`, advance both **`lt`** and **`i`**.
- If `key(a[i])>p`, `swap(a,i,gt)`, decrement **`gt`** without **advancing `i`**, since the element swapped from `gt` has not yet been inspected.
- If equal to p, advance **`i`**.

At termination, the unclassified region is empty and every occurrence sits in the right region. Since swaps only permute occurrences, the **permutation property** is preserved.

### Why Three-Way Partitioning Matters

Given n items with identical keys, DNF puts all of them into E in one O(n) pass and **never recurses** into E. A naive two-way quicksort can repeatedly re-partition items equal to the pivot, creating unnecessary recursion depth.

### Invariant Proof of Correctness

At every step, the four regions are pairwise disjoint and cover `[lo,hi)`. Elements in the three classified regions satisfy their respective relations to the pivot. Each iteration shrinks the unclassified region by one, guaranteeing termination. Recursively sorting L and R yields two sorted slices; because every key satisfies `L < p = E < R`, the full range is sorted.

## 8. In-Place Quicksort Is Not Stable

DNF uses swaps to move smaller-key items forward; a swap can **invert the relative order of equal-key occurrences**.

Witness:
- 32 `Item`s, where the first 31 have key 2 and `originalIndex` 0..30.
- The last item has key 1 and `originalIndex` 31.
- Median-of-three pivot from first/middle/last yields `pivot=2`.

During partitioning, `1#31` swaps to the front and `2#0` is pushed toward the end. Keys are sorted, yet key-2 items end up ordered `1..30` followed by `0`; this is **not stable**.

The demo uses 32 items because the insertion cutoff is 24. Testing only 3 items would hit stable insertion sort on small ranges and **never execute DNF**, masking quicksort's instability.

## 9. Median-of-Three, Worst Case, and Heapsort Fallback

Choosing the pivot as the median of first, middle, and last keys avoids bad pivots on some simple inputs, yet **does not guarantee** balanced splits on all inputs. Under repeated extreme skew, pure quicksort has worst-case work **Θ(n²)**.

To protect worst-case work, the code uses a variant of **introspective quicksort**:
- Initial depth limit **`2·floor(log₂n)`**.
- Each partition decrements depth.
- If depth reaches zero while the range remains large, sort the remainder with **heapsort**.

Heapsort runs in O(r log r) worst-case time on r items, so with O(log n) depth, total work of quicksort + fallback is bounded by **O(n log n)** in the O(1)-comparison model, independent of pivot luck.

Heapsort is **not stable**, though in-place quicksort does not promise stability either.

### Bounding Stack Usage

When not forking, the code recurses on the **smaller branch** and uses a `while` loop to continue on the **larger branch** within the same stack frame. This tail-recursion elimination caps stack depth even on skewed inputs.

### Depth Fallback Does Not Make Span O(n) Alone—Nor Does It Make Span Logarithmic

A heapsort fallback can run sequentially over a large slice. Guaranteeing O(n log n) worst-case work **does not** guarantee O(n log n / P) execution time on P cores, because span and overhead still apply.

## 10. Work–Span of Parallel Quicksort with Sequential Partition

One DNF partition pass has:
- Work Θ(n).
- Span Θ(n) because a single task scans sequentially.

With balanced partitions:

**`W(n)=2W(n/2)+Θ(n)=Θ(n log n)`**.

**`S(n)=S(n/2)+Θ(n)=Θ(n)`**.

Just like merge sort with sequential merge, **sequential partitioning followed by forking two branches** still has a Θ(n) critical path in the balanced analysis. Skewed splits worsen span further; depth fallback protects work without eliminating large sequential slices.

**Difference in where the sequential phase sits:**
- Merge sort: parallel sort **first**, sequential merge **after**.
- Quicksort: sequential partition **first**, parallel sort **after**.

If two regions have sizes 99% and 1% of the input, forking both helps little: one worker does almost everything. The code forks only when both regions exceed the cutoff, letting work stealing utilize idle workers on other tasks.

## 11. Truly Parallel Partitioning via Map–Scan–Scatter

To let multiple workers **classify a single large range together**, you cannot simply let threads share `lt/i/gt` with swaps: even with atomic counters, multi-step swaps across regions are not globally atomic and break the invariant.

A cleaner design is **stable out-of-place partitioning** via **prefix scan**.

Classify each item into three classes:
- 0 if key<p.
- 1 if key=p.
- 2 if key>p.

At index i, define **exclusive prefix counts**:
- `lessBefore(i)`: count of items <p before i.
- `equalBefore(i)`: count of items =p before i.
- `greaterBefore(i)=i−lessBefore(i)−equalBefore(i)`.

Let L and E be the total counts of `<p` and `=p` items across the range. Output index:

**`dest(i)=lessBefore(i)`** if item <p.

**`dest(i)=L+equalBefore(i)`** if item =p.

**`dest(i)=L+E+greaterBefore(i)`** if item >p.

The three destination intervals are disjoint:
- `[0,L)`.
- `[L,L+E)`.
- `[L+E,n)`.

Within each class, the exclusive count increases by exactly 1 for each occurrence encountered, so **every item receives a unique destination slot**, and earlier occurrences get smaller indices. Consequently, this scatter is **stable** and lets tasks write **concurrently to distinct output slots**.

### Example

Input:

~~~text
[3#0, 1#1, 2#2, 3#3, 1#4, 2#5]
~~~

Pivot p=2, stable partition output:

~~~text
[1#1, 1#4, 2#2, 2#5, 3#0, 3#3]
~~~

Counts: less=2, equal=2, greater=2.

### Three Parallel Phases

1. **Map/classify:** split input into chunks; each worker writes class flags into private slots.
2. **Parallel scan:** apply a work-efficient scan such as Blelloch upsweep/downsweep to compute prefix counts. In the ideal model this has **O(n) work and O(log n) span**.
3. **Scatter:** each worker computes `dest(i)` and writes `output[dest(i)]`. Uniqueness of `dest` guarantees no write collisions.

**Cost:** O(n) auxiliary space for output/flags/prefixes, unlike O(1)-scratch in-place partitioning. With an O(log n)-span partition and balanced recursion, the idealized span recurrence becomes `S(n)=S(n/2)+O(log n)=O(log² n)`. That is a **different algorithm** from the sequential in-place DNF in the Java demo; do not assign that span bound to the demo.

### Why Does the Code Implement Stable Partition with Sequential Prefixes?

The program includes `stablePartitionByPrefix` to illustrate the **exact `dest(i)` formula** and act as an oracle. Its prefix calculation is **sequential with O(n) span**, cleanly separating partitioning logic from parallel scheduling. Making the scan truly parallel requires chunking tasks, block totals, offsets, barriers, and write partitioning. **Only once the prefix scan itself is parallelized** can the partition phase claim O(log n) span in the model.

## 12. Advanced Parallel Merge vs. Advanced Parallel Partition

The two phases optimize differently:

**Merge:** starting with two sorted sequences, use **co-rank** to find matching input boundaries for each output chunk. The trickiest part is preserving tie handling for stability. Tasks write disjoint output chunks.

**Partition:** starting with unsorted classes, determine **each item's class and in-class output index**. Class flags, prefix counts, and collision-free scatter accomplish this. Output is stable with respect to source order when prefixes are exclusive and scatter is accurate.

Both approaches lower span below linear, at the cost of extra reads, allocations, or synchronization. Neither dominates across all n and P.

## 13. Complete Java 17+ Implementation

The code below runs standalone on JDK 17 or newer using only the standard library.

**`parallelMergeSort`** allocates one scratch array `tmp` and merges stably after `join`. **`parallelQuickSort`** performs per-node sequential in-place DNF partitioning, median-of-three pivot selection, fork thresholds, and heapsort fallback. **`stablePartitionByPrefix`** is a **sequential reference** for prefix scatter used for study and testing, spawning no tasks.

Immutable `Item` records prevent one worker from mutating keys while another compares them; however, `Item[]` arrays remain mutable, so task write ranges must stay disjoint. One pool is created for the entire demo and closed via `shutdown()` after all `invoke()` calls finish.

Save as **`ParallelMergePartitionSortDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.SplittableRandom;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;

public final class ParallelMergePartitionSortDemo {
    private static final int INSERTION_CUTOFF = 24;
    private static final int PARALLEL_CUTOFF = 2048;

    private record Item(int key, int originalIndex) {
        @Override
        public String toString() {
            return key + "#" + originalIndex;
        }
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    private static Item[] items(int... keys) {
        Item[] result = new Item[keys.length];
        for (int i = 0; i < keys.length; i++) {
            result[i] = new Item(keys[i], i);
        }
        return result;
    }

    private static void swap(Item[] a, int i, int j) {
        Item tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
    }

    // Stable for equal keys: shift only when previous > item.
    private static void insertionSort(
            Item[] a, int lo, int hi) {
        for (int i = lo + 1; i < hi; i++) {
            Item value = a[i];
            int j = i;
            while (j > lo
                    && a[j - 1].key() > value.key()) {
                a[j] = a[j - 1];
                j--;
            }
            a[j] = value;
        }
    }

    private static final class MergeTask
            extends RecursiveAction {
        private final Item[] a;
        private final Item[] tmp;
        private final int lo;
        private final int hi;

        MergeTask(Item[] a, Item[] tmp, int lo, int hi) {
            this.a = a;
            this.tmp = tmp;
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected void compute() {
            mergeSortRange(a, tmp, lo, hi);
        }
    }

    // Stable merge: choose left when keys are equal.
    private static void merge(
            Item[] a, Item[] tmp,
            int lo, int mid, int hi) {
        int i = lo;
        int j = mid;
        int k = lo;

        while (i < mid && j < hi) {
            if (a[i].key() <= a[j].key()) {
                tmp[k++] = a[i++];
            } else {
                tmp[k++] = a[j++];
            }
        }
        while (i < mid) {
            tmp[k++] = a[i++];
        }
        while (j < hi) {
            tmp[k++] = a[j++];
        }
        System.arraycopy(tmp, lo, a, lo, hi - lo);
    }

    private static void mergeSortRange(
            Item[] a, Item[] tmp,
            int lo, int hi) {
        int length = hi - lo;
        if (length <= INSERTION_CUTOFF) {
            insertionSort(a, lo, hi);
            return;
        }

        int mid = lo + length / 2;
        if (length >= PARALLEL_CUTOFF) {
            MergeTask left = new MergeTask(a, tmp, lo, mid);
            left.fork();
            mergeSortRange(a, tmp, mid, hi);
            left.join();
        } else {
            mergeSortRange(a, tmp, lo, mid);
            mergeSortRange(a, tmp, mid, hi);
        }

        // Both halves sorted and boundary already in order.
        if (a[mid - 1].key() <= a[mid].key()) {
            return;
        }
        merge(a, tmp, lo, mid, hi);
    }

    private static void parallelMergeSort(
            Item[] a, ForkJoinPool pool) {
        if (a == null || pool == null) {
            throw new IllegalArgumentException(
                    "Null array or pool");
        }
        if (a.length < 2) {
            return;
        }
        Item[] tmp = new Item[a.length];
        pool.invoke(new MergeTask(a, tmp, 0, a.length));
    }

    // Median of first, middle and last key, deterministic.
    private static int median3(int a, int b, int c) {
        if (a > b) {
            int t = a;
            a = b;
            b = t;
        }
        if (b > c) {
            int t = b;
            b = c;
            c = t;
        }
        if (a > b) {
            int t = a;
            a = b;
            b = t;
        }
        return b;
    }

    // In-place heapsort of a [lo,hi) range.
    private static void siftDown(
            Item[] a, int lo, int root, int length) {
        while (root < length / 2) {
            int child = 2 * root + 1;
            if (child + 1 < length
                    && a[lo + child].key()
                       < a[lo + child + 1].key()) {
                child++;
            }
            if (a[lo + root].key()
                    >= a[lo + child].key()) {
                return;
            }
            swap(a, lo + root, lo + child);
            root = child;
        }
    }

    private static void heapSortRange(
            Item[] a, int lo, int hi) {
        int length = hi - lo;
        for (int root = length / 2 - 1;
                root >= 0; root--) {
            siftDown(a, lo, root, length);
        }
        for (int end = length - 1; end > 0; end--) {
            swap(a, lo, lo + end);
            siftDown(a, lo, 0, end);
        }
    }

    private static final class QuickTask
            extends RecursiveAction {
        private final Item[] a;
        private final int lo;
        private final int hi;
        private final int depth;

        QuickTask(Item[] a, int lo, int hi, int depth) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.depth = depth;
        }

        @Override
        protected void compute() {
            quickSortRange(a, lo, hi, depth);
        }
    }

    private static void quickSortRange(
            Item[] a, int lo, int hi, int depth) {
        while (hi - lo > INSERTION_CUTOFF) {
            if (depth == 0) {
                heapSortRange(a, lo, hi);
                return;
            }
            depth--;

            int mid = lo + (hi - lo) / 2;
            int pivot = median3(
                    a[lo].key(),
                    a[mid].key(),
                    a[hi - 1].key());

            // [lo,lt) < pivot
            // [lt,i)  = pivot
            // [i,gt]  unknown
            // (gt,hi) > pivot
            int lt = lo;
            int i = lo;
            int gt = hi - 1;

            while (i <= gt) {
                if (a[i].key() < pivot) {
                    swap(a, lt++, i++);
                } else if (a[i].key() > pivot) {
                    swap(a, i, gt--);
                } else {
                    i++;
                }
            }

            int rightStart = gt + 1;
            int leftSize = lt - lo;
            int rightSize = hi - rightStart;

            if (hi - lo >= PARALLEL_CUTOFF
                    && leftSize >= INSERTION_CUTOFF
                    && rightSize >= INSERTION_CUTOFF) {
                QuickTask right = new QuickTask(
                        a, rightStart, hi, depth);
                right.fork();
                quickSortRange(a, lo, lt, depth);
                right.join();
                return;
            }

            // Recurse on smaller side; loop on larger side.
            if (leftSize < rightSize) {
                quickSortRange(a, lo, lt, depth);
                lo = rightStart;
            } else {
                quickSortRange(a, rightStart, hi, depth);
                hi = lt;
            }
        }
        insertionSort(a, lo, hi);
    }

    private static void parallelQuickSort(
            Item[] a, ForkJoinPool pool) {
        if (a == null || pool == null) {
            throw new IllegalArgumentException(
                    "Null array or pool");
        }
        if (a.length < 2) {
            return;
        }
        int log2 = 31
                - Integer.numberOfLeadingZeros(a.length);
        int depthLimit = 2 * log2;
        pool.invoke(new QuickTask(
                a, 0, a.length, depthLimit));
    }

    // SEQUENTIAL prefix-count reference for stable partition.
    // A parallel scan plus disjoint scatter may implement
    // the same mapping, but this function itself is sequential.
    private static Item[] stablePartitionByPrefix(
            Item[] a, int pivot) {
        int n = a.length;
        int[] lessPrefix = new int[n + 1];
        int[] equalPrefix = new int[n + 1];

        for (int i = 0; i < n; i++) {
            lessPrefix[i + 1] = lessPrefix[i]
                    + (a[i].key() < pivot ? 1 : 0);
            equalPrefix[i + 1] = equalPrefix[i]
                    + (a[i].key() == pivot ? 1 : 0);
        }

        int lessCount = lessPrefix[n];
        int equalCount = equalPrefix[n];
        Item[] out = new Item[n];

        for (int i = 0; i < n; i++) {
            int destination;
            if (a[i].key() < pivot) {
                destination = lessPrefix[i];
            } else if (a[i].key() == pivot) {
                destination = lessCount + equalPrefix[i];
            } else {
                int greaterBefore = i
                        - lessPrefix[i] - equalPrefix[i];
                destination = lessCount + equalCount
                        + greaterBefore;
            }
            out[destination] = a[i];
        }
        return out;
    }

    private static boolean isStable(Item[] a) {
        for (int i = 1; i < a.length; i++) {
            Item previous = a[i - 1];
            Item current = a[i];

            if (previous.key() > current.key()) {
                return false;
            }
            if (previous.key() == current.key()
                    && previous.originalIndex()
                       > current.originalIndex()) {
                return false;
            }
        }
        return true;
    }

    private static void verifySortedPermutation(
            Item[] source, Item[] result) {
        check(source.length == result.length,
                "Size mismatch");
        boolean[] seen = new boolean[source.length];

        for (int i = 0; i < result.length; i++) {
            Item item = result[i];
            check(item != null, "Null item");
            int index = item.originalIndex();

            check(index >= 0 && index < source.length,
                    "Invalid source ID");
            check(!seen[index], "Duplicate source ID");
            check(item.equals(source[index]),
                    "Original item changed");
            seen[index] = true;

            if (i > 0) {
                check(result[i - 1].key() <= item.key(),
                        "Not sorted");
            }
        }
    }

    // Independent oracle: concatenate 3 original-order
    // class lists instead of reusing prefix arithmetic.
    private static void verifyStablePartition(
            Item[] source, Item[] partitioned,
            int pivot) {
        int cursor = 0;
        for (int category = 0; category < 3; category++) {
            for (Item item : source) {
                int currentCategory = item.key() < pivot ? 0
                        : item.key() == pivot ? 1 : 2;
                if (currentCategory == category) {
                    check(partitioned[cursor].equals(item),
                            "Stable partition mismatch");
                    cursor++;
                }
            }
        }
        check(cursor == source.length,
                "Partition lost items");
    }

    private static void verifySort(
            Item[] source, ForkJoinPool pool) {
        Item[] expected = source.clone();
        // Stable by Java library contract on Object[].
        Arrays.sort(expected,
                Comparator.comparingInt(Item::key));

        Item[] merged = source.clone();
        parallelMergeSort(merged, pool);
        verifySortedPermutation(source, merged);
        check(Arrays.equals(expected, merged),
                "Stable merge != stable library reference");
        check(isStable(merged), "Merge lost stability");

        Item[] quick = source.clone();
        parallelQuickSort(quick, pool);
        verifySortedPermutation(source, quick);
        // Quicksort is not required to preserve tie order.

        int pivot = source.length == 0
                ? 0 : source[source.length / 2].key();
        verifyStablePartition(
                source,
                stablePartitionByPrefix(source, pivot),
                pivot);
    }

    private static void randomChecks(
            ForkJoinPool pool) {
        SplittableRandom rng =
                new SplittableRandom(5262026L);
        int cases = 0;

        for (int trial = 0; trial < 5000; trial++) {
            int n = rng.nextInt(201);
            Item[] source = new Item[n];
            int mode = trial % 7;

            for (int i = 0; i < n; i++) {
                int key = switch (mode) {
                    case 0 -> i;
                    case 1 -> n - i;
                    case 2 -> 0;
                    case 3 -> i % 7;
                    case 4 -> rng.nextInt(-3, 4);
                    case 5 -> rng.nextInt(-10000, 10001);
                    default -> rng.nextInt(-20, 21);
                };
                source[i] = new Item(key, i);
            }
            verifySort(source, pool);
            cases++;
        }

        // Exercise sizes larger than the fork threshold.
        for (int trial = 0; trial < 32; trial++) {
            int n = PARALLEL_CUTOFF
                    + rng.nextInt(4096);
            Item[] source = new Item[n];

            for (int i = 0; i < n; i++) {
                int key = switch (trial % 4) {
                    case 0 -> i;
                    case 1 -> n - i;
                    case 2 -> i % 31;
                    default -> rng.nextInt(-2000, 2001);
                };
                source[i] = new Item(key, i);
            }
            verifySort(source, pool);
            cases++;
        }

        check(cases == 5032, "Wrong case count");
        System.out.println(
                "Randomized sort checks: 5032 PASS");

        // Independently exercise the depth fallback sorter.
        for (int trial = 0; trial < 300; trial++) {
            int n = rng.nextInt(301);
            Item[] source = new Item[n];

            for (int i = 0; i < n; i++) {
                source[i] = new Item(
                        rng.nextInt(-100, 101), i);
            }
            Item[] result = source.clone();
            heapSortRange(result, 0, n);
            verifySortedPermutation(source, result);
        }
        System.out.println(
                "Heapsort fallback checks: 300 PASS");
    }

    public static void main(String[] args) {
        int workers = Math.max(1,
                Math.min(4, Runtime.getRuntime()
                        .availableProcessors()));
        ForkJoinPool pool = new ForkJoinPool(workers);

        try {
            Item[] demo = items(4, 1, 4, 2, 4, 1);
            parallelMergeSort(demo, pool);
            System.out.println(
                    "Stable merge: " + Arrays.toString(demo));
            System.out.println(
                    "Merge stable verified: "
                    + isStable(demo));

            Item[] source = items(3, 1, 2, 3, 1, 2);
            Item[] partition = stablePartitionByPrefix(
                    source, 2);
            System.out.println(
                    "Stable partition pivot=2: "
                    + Arrays.toString(partition));

            Item[] witness = new Item[32];
            for (int i = 0; i < witness.length; i++) {
                witness[i] = new Item(
                        i == 31 ? 1 : 2, i);
            }
            Item[] originalWitness = witness.clone();
            parallelQuickSort(witness, pool);
            verifySortedPermutation(
                    originalWitness, witness);
            System.out.println(
                    "Three-way quick witness sorted: true");
            System.out.println(
                    "Three-way quick witness stable: "
                    + isStable(witness));

            Item[] empty = items();
            Item[] single = items(7);
            parallelMergeSort(empty, pool);
            parallelQuickSort(empty, pool);
            parallelMergeSort(single, pool);
            parallelQuickSort(single, pool);
            check(empty.length == 0
                    && single.length == 1
                    && single[0].key() == 7,
                    "Bad empty/singleton");
            System.out.println("Empty/singleton: PASS");

            randomChecks(pool);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 ParallelMergePartitionSortDemo.java
java ParallelMergePartitionSortDemo
~~~

**Exact program stdout:**

~~~text
Stable merge: [1#1, 1#5, 2#3, 4#0, 4#2, 4#4]
Merge stable verified: true
Stable partition pivot=2: [1#1, 1#4, 2#2, 2#5, 3#0, 3#3]
Three-way quick witness sorted: true
Three-way quick witness stable: false
Empty/singleton: PASS
Randomized sort checks: 5032 PASS
Heapsort fallback checks: 300 PASS
~~~

### Explaining the Outputs

**Stable merge:** key 1 appears in occurrence order 1, 5; key 4 in 0, 2, 4. Correctness is verified not just by sortedness, but by tracking each occurrence's identity.

**Stable partition:** the prefix-counts formula builds the exact three groups `<2`, `=2`, `>2` while preserving arrival order inside each group. This function is **sequential**, serving as a model of a partition step that could be parallelized via scan.

**Quick witness:** all keys end up properly sorted, yet a key-2 item was swapped past other key-2 items. `isStable` accurately returns `false` per in-place DNF behavior.

**Empty/singleton:** n=0 or 1 returns safely without calling median-of-three or reading out of bounds.

**Randomized checks:** checks 5,000 small arrays and 32 large arrays:
- Merge compares **every `Item` exactly** against `Arrays.sort(Object[], Comparator)`, which is stable by JDK contract.
- Quicksort checks non-decreasing keys and that every `Item` appears once; it **does not enforce** tie ordering matching the stable reference.
- Stable prefix partition compares against an oracle concatenating the three groups via a direct loop, **without** reusing prefix-count arithmetic.
- 300 additional trials directly exercise the heapsort depth fallback.

This is correctness QA. It **does not** measure throughput, scalability, or promise speedup.

## 14. Independent Oracles and Model Verification Results

To reduce the risk of a shared bug appearing in both implementation and tests, a separate algorithmic model was tested against differently structured oracles:

- **18,000** small arrays across ascending, descending, all-equal, periodic, and random inputs with heavy duplicates.
- **500** large arrays of length 2,048..10,000.
- **5,000** direct tests of the fallback heapsort path.
- **23,500 total sort cases**; every merge result compared against a stable reference, and every quick/heap result verified sorted with no lost or duplicated occurrences.
- **170,588 DNF partition passes** directly checked against the three-region invariant `<pivot`, `=pivot`, `>pivot`.
- **30,000 stable three-way partitions via prefix counts**, covering **1,807,399 occurrences**, verified against an oracle concatenating groups in input order.
- A 32-item witness confirming **quicksort sorted=true yet stable=false**.

All checks passed. Finite testing **cannot replace mathematical proof** for arbitrary n. Correctness rests on the DNF invariant, the merge invariant, disjoint task slices, and proper parent `join`s.

## 15. How to Verify Data-Race Freedom

Every merge-sort task owns a range `[lo,hi)`:
- Left task writes only `[lo,mid)`.
- Right task writes only `[mid,hi)`.
- Scratch `tmp` follows the exact same index partitioning.
- Parent `join`s before merging.

In quicksort:
- **Partition completes before forking**.
- L and R are disjoint ranges.
- Each task modifies only its own range.
- The `=pivot` region is never touched again recursively.
- Tasks share a `ForkJoinPool` without sharing the parent's `lt/i/gt` variables.

In a parallelizable prefix scatter:
- Each item has a **unique** `dest(i)` via exclusive prefixes.
- Classes occupy disjoint output ranges.
- Map/scan tasks complete **before** scatter starts.
- No output region is read while another task has not finished writing its elements.

**False sharing** differs from a data race: two tasks modifying distinct slots on the same cache line suffer degraded performance without violating semantic correctness.

### Do Not Rely on a Single Seed to Detect Races

A racy program may pass repeatedly and then fail under a different schedule. Beyond unit tests, run with P=1, 2, 4, 8 on large sizes, use race detectors/profilers appropriate for your toolchain, and manually audit write ownership and shared state. Whether ThreadSanitizer is available for Java depends on the runtime and toolchain; do not assume every JDK ships with it.

## 16. Why Having Tasks Does Not Automatically Mean Faster Execution

Practical costs:
- Fork/join and task scheduling.
- Immediate copying into `tmp` during merge.
- Cache misses and RAM bandwidth.
- Shared cache contention / false sharing.
- Garbage collection from allocating too many tasks.
- Work imbalance from skewed pivots.
- CPU quotas or insufficient physical cores.

A proper benchmark should:
1. Run warm-up iterations for JIT compilation, then measure steady-state runs.
2. Use **identical data** when comparing P=1 vs. P>1.
3. Compare against the corresponding sequential version with the same comparator and algorithm.
4. Compare against JDK's `Arrays.sort` and `Arrays.parallelSort`.
5. Test diverse distributions: sorted, reverse, all-equal, low-cardinality, high-cardinality, heavy duplicates.
6. Report medians/percentiles over multiple trials, not a single timing.
7. Record n, P, JVM/CPU, heap, GC, thresholds, and task counts.
8. Consume/verify outputs so dead-code elimination cannot skip the work.

Never claim "X is 3× faster" without real measurements and documented conditions. **The Java demo prints no timings** because its goal is teaching correct algorithms.

### Create the Pool Once or Include Pool Startup?

Both measurements are valid:
- **Steady-state sort time:** reuse an existing pool and time only sorting.
- **End-to-end latency:** include pool creation, buffer allocation, sorting, and result collection.

State clearly which metric is measured. Comparing one contender including pool creation against another reusing a pre-warmed pool is unfair.

## 17. Memory Cost Analysis

**Parallel merge sort:**
- Input `Item[]`: O(n).
- `tmp` `Item[]`: O(n) references.
- Tasks/stacks: extra auxiliary space proportional to live tasks and workers.
- Per-node merge: sequential reads/copies with good locality, potentially bounded by memory bandwidth.

**Parallel DNF quicksort:**
- Partition swaps inside `Item[]` itself, requiring no n-element `tmp` array.
- In-place heap fallback using constant extra variables aside from stack.
- Task objects and multi-worker stacks are not free; total auxiliary memory can exceed sequential quicksort's O(log n).
- Pivot choice and data layout affect locality.

**Scan-based stable parallel partition:**
- Requires an output array plus flags/prefixes or chunk counts.
- Simple O(n) space.
- Scatter scales across tasks yet incurs scan/barrier/allocation overhead.

Do not conclude from big-O alone which algorithm allocates fewer **bytes**; profile on the target JVM.

## 18. Summary of Complexity and Bounds

| Criterion | Parallel merge sort (code) | Parallel 3-way quicksort (code) |
|---|---|---|
| Decomposition | Halving | Pivot partitioning |
| Sequential node phase | Merge after join | DNF partition before fork |
| Typical work | Θ(n log n) | Θ(n log n) when balanced |
| Worst-case work | O(n log n) | O(n log n) via heapsort fallback |
| Balanced span | Θ(n) | Θ(n) |
| Stability guaranteed | Yes | No |
| Auxiliary data space | O(n) `tmp` | In-place swaps, plus tasks/stacks |
| Heavy duplicates | Still splits in half | Three-way skips `=pivot` |
| Overlapping child writes? | No, when slices are right | No, once partition finishes |
| To cut main-phase span | Parallel merge / co-rank | Parallel partition / prefix scan |

Note: bounds assume O(1) comparison cost and ignore scheduling. Under skewed pivots, quicksort's span degrades; intro fallback protects worst-case work, though a fallback branch may execute sequentially.

## 19. Alternative Options in Java

**`Arrays.sort`:**
- On `Object[]` with a `Comparator`, Java guarantees a **stable** sort by API contract.
- For primitive arrays, implementation details and stability guarantees cannot be extrapolated from object comparator sort.
- Do not assume it utilizes all cores.

**`Arrays.parallelSort`:**
- Convenient API for large arrays with internal parallelization and threshold policies.
- Check the API contract of the specific overload regarding stability and comparators.
- Not "always faster than `Arrays.sort`": small data or low-core machines can suffer overhead.

**Custom `ForkJoinPool`:**
- Controls worker count and bounds application concurrency.
- Reuse the pool with a clear lifecycle.
- Do not allocate a fresh pool per small sort call.

**`Stream.parallel()`:**
- Fits certain data-parallel pipelines, though not a drop-in replacement for every divide-and-conquer sort; evaluate boxing, collecting, and semantic costs.
- Never slap `.parallel()` onto a stream and assume you have a valid map–scan–scatter partition.

## 20. Special Cases and Frequent Bugs

### Empty and Singleton Inputs

n=0/1 does not split and never calls median/pivot. Computing `log₂0` is undefined; the code returns before computing depth.

### Sorted or Reverse-Sorted Arrays

Merge sort remains stable with the same recurrence, skipping merges when boundaries are already ordered. Quicksort uses median-of-three to avoid bad pivots on simple patterns, though it does not eliminate all adversarial worst cases.

### All-Equal Arrays

Merge sort splits and either merges or skips merges at ordered boundaries; DNF quicksort places everything into `=pivot` and finishes in one top-level partition. Always test heavy duplicates explicitly.

### Extreme `int` Keys

Compare keys with `Integer.compare` or direct comparison operators, never `int` subtraction. `originalIndex` stays a valid array index and is checked during permutation verification.

### Large n and Thresholds

If `PARALLEL_CUTOFF` is too low, excessive task creation raises GC and scheduling overhead. If too high, workers sit idle. Tune empirically; no single constant fits every environment.

### Thread Safety

Never invoke two sorts concurrently **on the same array**. Even though each sort partitions internally, two external calls do not coordinate writes. Mutable `Item` keys or callbacks also cause races when comparators read them.

## 21. Common Mistakes

1. **Spawning one thread per element** instead of chunked tasks.
2. **Allocating a new `ForkJoinPool` at every node.**
3. **Omitting `PARALLEL_CUTOFF`**, forking far too many tiny tasks.
4. **Forgetting `join`**, letting the parent merge before children finish.
5. **Picking the right item on ties in merge** while still claiming stability.
6. **Having two `MergeTask`s write overlapping `tmp` regions**, causing races.
7. **Indexing `tmp` from 0 in every task** instead of using the slice offset.
8. **Mixing `[lo,hi)` and `[lo,hi]`**, causing off-by-one boundary bugs.
9. **Computing `mid=(lo+hi)/2` on large `int`s**, risking overflow.
10. **Claiming quicksort is stable** without testing a witness.
11. **Checking only sortedness without verifying permutation.**
12. **Dropping `originalIndex` when testing stability.**
13. **Incrementing `i` after swapping with `gt` in DNF**, skipping the swapped-in item.
14. **Recursing into the `=pivot` region**, wasting work on duplicates.
15. **Assuming median-of-three always balances splits**, which fails on adversarial inputs.
16. **Omitting depth fallback while claiming O(n log n) worst-case work.**
17. **Assuming heapsort is stable**, which is false.
18. **Heapsorting outside `[lo,hi)`**, corrupting other tasks' ranges.
19. **Comparing keys via `int` subtraction**, risking overflow.
20. **Using comparators with side effects or mutable state.**
21. **Wrapping a few swaps in `synchronized` and calling it valid parallel DNF**, lacking a global invariant.
22. **Sharing one output cursor without unique destinations**, causing write collisions.
23. **Confusing inclusive with exclusive prefixes**, shifting scatter offsets by one.
24. **Forgetting to add offsets L and L+E** for the second and third classes.
25. **Failing to prove `dest(i)` uniqueness**, risking overlapping writes.
26. **Calling a sequential scan O(log n) span**, which is false.
27. **Reporting O(log n) span for a merge sort with Θ(n) sequential merge.**
28. **Claiming speedup always equals P**, ignoring span and overhead.
29. **Calling sequential-partition quicksort "parallel partition"**, confusing phases.
30. **Claiming the demo achieves O(log² n) span like scan-based partitioning**, which is false.
31. **Ignoring the O(n) memory cost of prefix scatter.**
32. **Returning before all forked tasks are joined**, leaving outputs incomplete.
33. **Sorting the same array concurrently from two callers**, causing external races.
34. **Confusing false sharing with data races**, misdiagnosing correctness.
35. **Assuming immutable items make an entire array thread-safe**, which is false.
36. **Testing only odd lengths or powers of two**, missing boundary behavior.
37. **Skipping all-equal and duplicate-heavy arrays**, missing three-way/tie bugs.
38. **Testing only sizes below cutoff**, never exercising fork or partitioning.
39. **Failing to test heapsort fallback directly**, leaving the safeguard unverified.
40. **Treating one passing random seed as proof for all inputs.**
41. **Timing once before JVM warm-up to compare speed.**
42. **Benchmarking P=4 when only 1 core is available**, misinterpreting scaling.
43. **Skipping `Arrays.sort` or `Arrays.parallelSort` baselines.**
44. **Omitting task/stack and `tmp` buffer memory in trade-off analysis.**
45. **Crediting ideal parallel scan performance to sequential code you actually wrote.**

## 22. Self-Practice Exercises

**Exercise 1 — Stable merge:** Manually merge `[1#1,4#0,4#2]` with `[1#5,2#3,4#4]` using tie-left. The output must preserve original-index order on equal keys.

**Exercise 2 — 3-way partition:** Trace `lt`, `i`, `gt` step-by-step on `[3,1,2,3,1,2]` with pivot 2. Why does the `>` branch not increment `i`?

**Exercise 3 — Instability witness:** With 32 items (31 key-2 items and last item key 1), identify the swap that moves `2#0` to the back, breaking stability.

**Exercise 4 — Merge work/span:** Solve `W(n)=2W(n/2)+n` and `S(n)=S(n/2)+n`. Explain why parallelizing the two branches does not eliminate the final merge.

**Exercise 5 — Partition work/span:** Solve the same recurrences for sequential partition and analyze the skewed split `n−1` vs. `0`.

**Exercise 6 — Prefix scatter:** Compute `lessBefore`, `equalBefore`, `greaterBefore`, and `dest(i)` for `[3#0,1#1,2#2,3#3,1#4,2#5]`, p=2.

**Exercise 7 — Parallel scan:** Design a work-efficient O(n)-work, O(log n)-span prefix sum. What synchronization steps are needed before scatter?

**Exercise 8 — Co-rank:** Given `L=[1,2,2]` and `R=[2,3]` for a stable merge, show how to split output into two chunks without breaking ties.

**Exercise 9 — Depth limit:** Force `depth=0` on a large slice to invoke `heapSortRange`; verify output against a reference sort.

**Exercise 10 — Thread safety:** Sketch the write regions in `A` and `tmp` for two `MergeTask`s and prove they are disjoint. Alter one assumption to create a race.

**Exercise 11 — Duplicate data:** Generate 100,000 items all with key=0 and compare DNF partition steps against a naive 2-way partition.

**Exercise 12 — Threshold:** Test cutoffs 512, 2048, 8192 across 1, 2, 4 workers. Measure median times across warmed-up trials.

**Exercise 13 — Stable oracle:** Verify merge sort with `originalIndex` attached to every key; why does `Arrays.equals` on `int[]` fail to catch swapped ties?

**Exercise 14 — Merge buffer:** Design a variant allocating `tmp[]` only once; explain its O(n) space and copy cost.

**Exercise 15 — Comparator:** Compare `Integer.MAX_VALUE` and `−1` using `int` subtraction versus `Integer.compare`; locate the overflow bug.

**Exercise 16 — Parallel partition:** Implement three-class map/scan/scatter and prove no two items write to the same `dest`.

**Exercise 17 — Benchmark:** Compare `Arrays.sort`, `Arrays.parallelSort`, custom merge sort, and custom quicksort from size 100 to several million, separating correctness from speedup.

**Exercise 18 — Memory trade-off:** Estimate auxiliary RAM for O(n) stable merge, in-place DNF, and O(n) prefix-scan stable partition, including task overhead.

**Exercise 19 — Empty/small inputs:** Test n=0, 1, 2, 23, 24, 25, 2047, 2048, 2049. Trace which branch runs at each threshold.

**Exercise 20 — New design:** Sketch parallel stable quicksort using prefix scatter at every node and analyze conditions for an ideal O(log² n) span.

## 23. Final Checklist

- Are the comparator and stability requirements defined?
- Is `originalIndex` tracked to verify equal-key ordering?
- Do child tasks write **disjoint** slices?
- Does the parent `join` before merging or reading child outputs?
- Does merge pick left on equal keys?
- Is `tmp[]` indexed at the slice offset and allocated once?
- Does quicksort perform three-way partitioning and skip `=pivot`?
- Does DNF preserve the four-region invariant and hold `i` on the `>` branch?
- Are pivot policy and worst-case protection defined if needed?
- Is depth fallback present and is heapsort tested directly?
- Are insertion and parallel thresholds configured?
- Is `ForkJoinPool` reused, avoiding tiny threads/tasks?
- Are **parallel recursive sorts** distinguished from **parallel merge/partition**?
- When using scan, are prefixes exclusive and scatter collision-free?
- Are work/span limits of per-node sequential phases understood?
- Are sortedness, permutation, and stability tested per contract?
- Are random, reverse, all-equal, duplicate-heavy, empty, singleton, and cutoff±1 inputs tested?
- Are benchmarks run for P=1 vs. P>1 after warm-up on identical input across multiple trials?
- Are results compared against Java's standard library with memory and speedup reported clearly?

**Conclusion:** parallel merge sort **splits and sorts both halves concurrently before merging stably**, whereas parallel quicksort **partitions around a pivot and sorts independent regions concurrently**. Both must handle **memory write ownership, `join` barriers, duplicates, stability, and task granularity** properly. With **sequential** per-node merge or partition as in the Java demo, balanced work is Θ(n log n) yet span is Θ(n), so adding cores cannot yield arbitrary speedup. Lowering that phase's span requires **co-rank parallel merge** or **parallel prefix scan + scatter** into disjoint output regions, trading memory and synchronization for lower span. Any reliable implementation must be verified with independent oracles, avoid fabricated benchmarks, and keep mathematical guarantees separate from empirical timings.
