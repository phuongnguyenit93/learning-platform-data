# Reducing Combine Cost and Reusing Workspace

**Divide and conquer** solves a large problem by breaking it into subproblems, solving each part, and **combining** the results. Many solutions focus only on how to split and how many recursive calls to make while overlooking two major costs: **the combine step can repeat work**, and **allocating or copying memory on every call can introduce heavy overhead**.

This lesson presents a verifiable optimization methodology: analyze the combine step accurately, skip unnecessary combines, fold compatible work into a single pass, and **reuse one auxiliary workspace** across the entire recursion tree. Merge sort serves as the running example because merging two sorted halves illuminates both time and memory costs. A complete Java 17+ program at the end demonstrates stable sorting, skipping merges when halves are already ordered, sharing one buffer, and **counting inversions right inside the merge pass**.

## 1. Where Does Combining Fit in Divide and Conquer?

A divide-and-conquer solution typically has three steps:

1. **Divide:** break the input into smaller parts.
2. **Conquer:** solve the subproblems, usually recursively.
3. **Combine:** merge sub-results into the solution for the whole input.

Total time can be modeled with the relation:

```text
T(n) = a * T(n/b) + D(n) + C(n)

a    = number of subproblems solved
n/b  = approximate size of each subproblem
D(n) = cost of dividing and bookkeeping
C(n) = cost of combining
```

This is a **model** for roughly equal-sized subproblems, not a formula to apply blindly to every recursion. For instance, quicksort's partition sizes depend on the pivot; partitioning happens at the current level and combining does almost nothing. Merge sort splits cleanly in half, yet must **merge** two sorted parts.

In merge sort, index splitting is `O(1)`, each half has size roughly `n / 2`, and merging two halves totaling `n` elements takes `O(n)`:

```text
T(n) = 2T(n/2) + Θ(n)
     = Θ(n log n)          (n > 1, with rounding as needed)
```

If combining is done naively—such as **rescanning a half repeatedly** or using two nested loops across both halves—combine cost can rise to `Θ(n²)`, yielding:

```text
T(n) = 2T(n/2) + Θ(n²) = Θ(n²)
```

Conversely, if a problem only aggregates scalar values from two sub-results, combining may take `O(1)`; with two subproblems of size `n / 2`, `2T(n/2) + O(1)` runs in `O(n)` time. So before micro-optimizing loop syntax, ask: **How much work does combine do at each node?** and **Which work is actually necessary?**

## 2. Distinguishing Three Costs Often Lumped Together

In a real program, combining can incur:

- **Data processing operations:** comparisons, accumulations, merging, updating data structures.
- **Data movement:** array copies, creating subarrays, boxing objects, writing elements between buffers.
- **Memory management:** allocations, zero-initialization, short-lived object churn, garbage collection pressure, CPU cache effects.

Not every improvement changes Big-O.

**Example:** Merge sort allocating a fresh buffer per merge and merge sort reusing one shared buffer both take **`Θ(n log n)`** comparisons and element moves in general. However, the shared-buffer version eliminates repeated `new` calls, cuts total temporary memory allocated, and makes memory behavior far more predictable.

By contrast, eliminating a nested loop that drops per-merge cost from `O(n²)` to `O(n)` **changes the overall asymptotic complexity**. Never claim "reduced from `O(n log n)` to `O(n)`" just for hoisting a buffer outside the merge function if merge work itself is unchanged.

### Questions for Auditing Combine Cost

| Question | Purpose |
| --- | --- |
| At size `m`, how many elements does one combine touch? | Estimate `C(m)` |
| Are elements read or written multiple times unnecessarily? | Spot redundant copies or repeated scans |
| Can an extra statistic be maintained during combine? | Fold multiple passes into one |
| Do the two halves' outputs already satisfy order? | Potentially skip combine |
| Where and how often is the buffer allocated? | Distinguish live footprint from total allocations |
| Can calls share workspace or are they running in parallel? | Define ownership, prevent overwrites/races |

## 3. Core Example: Merging Two Sorted Ranges

Suppose array `a` holds two **half-open** ranges:

- Left range `[lo, mid)` already sorted in non-decreasing order.
- Right range `[mid, hi)` already sorted in non-decreasing order.

A merge uses two pointers `i = lo`, `j = mid` and a write index `k = lo`. At each step, compare the two unconsumed fronts; take the smaller element and advance that side's pointer.

Example:

```text
Left: [1, 4, 8]      Right: [2, 3, 7]

Take 1 (left), 2 (right), 3 (right),
4 (left), 7 (right), 8 (left)

After merge: [1, 2, 3, 4, 7, 8]
```

Since each write consumes **exactly one element** and advances one pointer, merging `m` elements takes **`Θ(m)`** in the standard array model—no need to compare every pair across the two halves.

**Stability:** when the two front values are equal, favor the **left half** (`left <= right`). If each half already preserves the relative order of equal-key records, this merge preserves that order too. On a primitive `int[]` array, equal numbers are indistinguishable; stability matters when elements are records with keys and payloads.

### Why Is Direct In-Place Merging Into the Same Array Tricky?

Writing straight into the start of `a` while still reading both halves from `a` can **overwrite unread elements** on either side. A simple, safe approach reads from an **auxiliary array holding a copy of the slice** and writes back into the main array.

Conceptual snippet:

```java
System.arraycopy(a, lo, aux, lo, hi - lo);
int i = lo;
int j = mid;

for (int k = lo; k < hi; k++) {
    if (i >= mid) {
        a[k] = aux[j++];
    } else if (j >= hi) {
        a[k] = aux[i++];
    } else if (aux[i] <= aux[j]) {
        a[k] = aux[i++];
    } else {
        a[k] = aux[j++];
    }
}
```

This snippet assumes **`aux` is already allocated large enough and covers `[lo, hi)`**. It is not a standalone Java program; the runnable version is in Section 9.

## 4. Optimization 1: Reusing a Single Auxiliary Array

### Inefficient Approach: Allocating on Every Call

A common pattern slices left and right subarrays via `Arrays.copyOfRange` at every recursion level, then allocates another output array when merging. While functionally correct, every level allocates multiple temporary arrays and copies data repeatedly.

For `n` elements:

- A binary split tree down to single elements has roughly **`n − 1` combine nodes**.
- If every node allocates at least one temporary array, **allocation count** reaches `Θ(n)`.
- Total length of arrays/copies allocated across all levels can reach **`Θ(n log n)`** in typical implementations.
- **Simultaneously live memory** and **peak memory** depend on when arrays are freed, how many stay referenced on the stack, and runtime behavior; never automatically equate "`Θ(n log n)` total allocations" with "`Θ(n log n)` peak memory".

Allocating many small arrays increases allocation, zeroing, object bookkeeping, and GC overhead on the JVM. Even when not always the primary bottleneck, it is a clear, avoidable cost.

### Recommended Approach: Allocate Once

Structure the functions in two layers:

```text
sort(a):
    aux = new array of length a.length
    mergeSort(a, aux, 0, a.length)

mergeSort(a, aux, lo, hi):
    sort left half (reuse aux)
    sort right half (reuse aux)
    merge current segment using aux[lo .. hi)
```

**Key properties:**

- Only **one `aux` array of length `n`** is allocated for the entire sort.
- Recursive calls pass only **references to the same array** and bounds `lo, mid, hi`; halves are never copied into new arrays.
- Calls execute **sequentially**; when merging a parent slice, both child merges have finished, so reusing `aux` over time is safe.
- During a merge, all reads come from `aux[lo..hi)` after copying from `a`, and all writes go to `a[lo..hi)`.
- Elements **outside the current slice** are never touched.

Here, "reuse" means **reusing storage capacity**, not skipping necessary merge reads/writes. Total merge sort time stays `O(n log n)` in general; auxiliary space for `aux` drops cleanly to **`O(n)`** with one buffer.

### One Buffer Across Multiple External Calls?

If a service performs many sorts back to back, reusing a workspace across calls can cut allocations further, provided **buffer ownership and lifetime** are clearly defined. Never share an unsynchronized `static` array across threads: concurrent calls will overwrite each other's data. Allocate per task or use a properly managed pool with explicit acquire/release and capacity limits.

In the complete code below, the buffer is allocated **once per `analyze` invocation**, with no shared static state and without mutating the caller's input.

## 5. Optimization 2: Skipping Merge When Already Ordered

Once both halves are sorted ascending, we know:

```text
a[lo .. mid)   is sorted ascending
a[mid .. hi)   is sorted ascending
```

If the **last element of the left half is no larger than the first element of the right half**:

```text
a[mid - 1] <= a[mid]
```

then **the entire slice `[lo, hi)` is already sorted**. We can skip `merge`, skip `System.arraycopy`, and avoid reading/writing the slice again.

```java
mergeSort(a, aux, lo, mid);
mergeSort(a, aux, mid, hi);

// Only when the two halves do not already join in ascending order:
if (a[mid - 1] <= a[mid]) {
    return; // Skip merge
}
merge(a, aux, lo, mid, hi);
```

This check is safe because both halves are **already guaranteed sorted** before comparing. It cannot be used without first completing both child calls; checking two boundary elements of **unsorted slices** proves nothing.

**Merge-skip example:**

```text
Sorted left: [1, 2, 3]    Sorted right: [4, 5, 6]
a[mid-1] = 3 <= a[mid] = 4
=> [1, 2, 3, 4, 5, 6] is already sorted; skip copy/merge.
```

On already-sorted input, **every combine node** in the merge sort tree skips merging after a single boundary comparison. Since the tree has `O(n)` nodes, this variant runs in **`O(n)`** time on already-sorted inputs (including one initial clone if preserving the original array), instead of performing `O(n log n)` element moves. General/worst-case time remains **`O(n log n)`**.

On **equal** boundary elements, `<=` remains safe and stable: the left half stays before the right half in the joined slice. Using `<` is still order-correct yet performs unnecessary merges on inputs with many duplicates.

### When Does Merge Skipping Not Help?

On reversed input `[9, 7, 5, 3, 1]`: at many nodes, the left half's maximum exceeds the right half's minimum, so real merges must execute. The check adds only `O(1)` comparison per node in exchange for saving substantial copying on sorted or nearly sorted data.

## 6. Optimization 3: Folding Extra Computation Directly Into Merge

Many divide-and-conquer problems do not stop at sorting—they also compute **relationships between the two halves**. Merging first and then scanning pairs afterward can be slow. Instead, exploit the fact that **both halves are sorted** and compute the statistic directly during the merge pass.

Example: **inversions**—pairs of indices `i < j` with `a[i] > a[j]` in the original array. The inversion count measures how "out of order" a sequence is.

For array:

```text
a = [3, 1, 2]
Inversions: (3,1), (3,2)
Total = 2
```

Split inversions into three kinds:

1. Pairs wholly inside the left half.
2. Pairs wholly inside the right half.
3. **Cross pairs**, one element in the left half and one in the right half.

The first two are counted recursively. Cross pairs are counted while merging the **two sorted halves**.

With pointer `i` in the left half and `j` in the right half:

- If `aux[i] <= aux[j]`, emit `aux[i]` to output; it forms no cross inversions with remaining right elements.
- If `aux[i] > aux[j]`, emit `aux[j]` first. Because the left half is sorted ascending, **all `mid - i` remaining elements in the left half also exceed `aux[j]`**. Add `mid - i` directly to the counter instead of looping over pairs.

Illustration:

```text
Sorted left: [2, 5, 8]        Sorted right: [3, 7]

i at 2, j at 3: take 2, add 0.
i at 5, j at 3: take 3, add 2 inversions
                (5,3) and (8,3).
i at 5, j at 7: take 5, add 0.
i at 8, j at 7: take 7, add 1 inversion (8,7).
Total cross inversions = 3.
```

This adds only **`O(1)`** work per element emitted during merge, keeping overall runtime **`O(n log n)`**. Naive pairwise comparison takes **`O(n²)`**.

**Compatibility with merge skipping:** if both halves are sorted and `a[mid - 1] <= a[mid]`, then **every left value is `<=` every right value**. Thus there are **0 cross inversions** and combining can be skipped safely, keeping both sorting and inversion counting exact. Inversions inside each half remain preserved.

**Use `long` for counts:** for `n` elements, inversions can reach `n(n − 1) / 2`, overflowing `int` for large `n`. In Java, accumulate in `long`, and avoid subtracting two `int`s to compare because subtraction can overflow.

## 7. Proving Correctness of the Buffer-Reusing Solution

An optimized merge sort must prove both **output correctness** and **workspace reuse safety**.

### Merge Invariant

Assume `aux[lo..mid)` and `aux[mid..hi)` are sorted. At the start of each write to index `k`:

- `a[lo..k)` holds the **`k − lo` smallest values** from the union of both halves in non-decreasing order.
- `i` and `j` point to the first **unconsumed** elements of the left and right halves.
- Every element in both halves is read and written **exactly once** per merge pass.
- Equal-key elements are taken from the left half first (preserving stability).

**Initialization:** `k = lo`, output slice empty, `i = lo` and `j = mid`, so the invariant holds.

**Maintenance:** the next smallest unconsumed element must be at `i` or `j`. Picking the smaller (or left on ties) and advancing that pointer keeps `a[lo..k]` non-decreasing with the smallest consumed elements.

**Termination:** after `hi − lo` iterations, every element from both halves has been placed, so `a[lo..hi)` is the complete, sorted, stable multiset union.

### Why Does Reusing `aux` Not Corrupt Data?

Before **each merge pass**, the code executes:

```java
System.arraycopy(a, lo, aux, lo, hi - lo);
```

From that point until the merge finishes, all **reads of slice inputs** happen on `aux`, while all **output writes** go to `a`. Hence writing `a[k]` cannot clobber unread data in `aux`. Both child calls have already completed before the parent calls `merge`, so the parent overwriting regions of `aux` used earlier by children is **completely safe**.

This reuse relies on **sequential execution order and scoped slices**. Running two overlapping `aux` merges concurrently causes a data race; never copy a sequential workspace design straight into parallel code without proper memory ownership rules.

### Induction Over Ranges

- **Base case:** a 0- or 1-element slice is already sorted with `0` inversions.
- **Inductive step:** both halves are sorted and internally counted by the inductive hypothesis. If `a[mid - 1] <= a[mid]`, the joined slice is already sorted with `0` cross inversions. Otherwise, merging per the invariant produces sorted output and adds every cross inversion accurately. Summing all three categories gives the exact slice inversion count.
- **Conclusion:** the top-level call returns a sorted copy of the input along with its exact initial inversion count.

### Termination Proof

Every recursive call with length `m > 1` splits into two slices strictly shorter than `m`. Leaves have length `0` or `1`. The merge loop, when run, increments `k` up to `hi`, consuming one element per step. Problem size strictly decreases, so the algorithm terminates.

## 8. Post-Optimization Time and Space Cost

Assume `n ≥ 1` and `int` comparison/write costs `O(1)`:

| Component | Time | Space |
| --- | --- | --- |
| Clone input to protect caller array | `O(n)` | `O(n)` for copy |
| Single `aux` allocation | `O(n)` allocation/zeroing in array model | `O(n)` |
| Two recursive merge sort calls | `2T(n/2)` approx. | `O(log n)` recursion stack |
| Check `a[mid − 1] <= a[mid]` | `O(1)` per node | `O(1)` |
| Actual merge on length `m` | `Θ(m)` | Reuses `aux` |
| Cross-inversion counting during merge | `O(1)` extra per selection | `O(1)` counter |
| **General / worst case** | **`O(n log n)`** | **`O(n)`** total auxiliary space |
| **Already sorted input** | **`O(n)`** for copy, init, and node checks | `O(n)` |

**Two arrays of length `n` are still `O(n)` space**, not `O(n²)`: the code holds `work = input.clone()` and `aux = new int[n]`, plus `O(log n)` stack, totaling `O(n)`. If the API is permitted to **mutate the input in place**, the clone can be dropped, keeping only the `n`-element `aux` (still `O(n)`).

If you only need **ascending sorting** without counting inversions, remove the `long` counter and additions while keeping the exact same buffer-reusing merge structure.

### *Live* Space vs. *Total Allocated* Space

Suppose old code allocates a temp array on every merge. Total array cells allocated over the algorithm's lifetime can reach `Θ(n log n)`, yet temp arrays can be freed after each call. Thus **total lifetime allocations** and **peak memory usage** are distinct. Using one `aux` of length `n` eliminates repeated allocations, though it does not reduce total bytes read/written across all merges from `Θ(n log n)` to `O(n)`.

For already-sorted arrays, **merge skipping** is what actually reduces **element movement on that input**. Without merge skipping, divide and conquer still runs full merges even when both halves are already ordered.

## 9. Complete Java 17+ Program

This program clones the input, reuses **one single `aux` array** across all merges, counts inversions, and tracks how many combine nodes **actually merged** vs. **were skipped**. Those metrics show that on sorted inputs, unnecessary merges are eliminated.

Save as **`MergeWorkspaceReuse.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class MergeWorkspaceReuse {
    record Report(int[] sorted, long inversions, int merges, int skipped) {}

    private static final class Counters {
        long inversions;
        int merges;
        int skipped;
    }

    public static Report analyze(int[] input) {
        Objects.requireNonNull(input, "input must not be null");

        int[] work = input.clone();       // Do not mutate caller's input
        int[] aux = new int[work.length]; // Allocate one buffer for the whole tree
        Counters counters = new Counters();

        splitAndMerge(work, aux, 0, work.length, counters);
        return new Report(
                work,
                counters.inversions,
                counters.merges,
                counters.skipped);
    }

    // Uses half-open range [lo, hi).
    private static void splitAndMerge(
            int[] a, int[] aux, int lo, int hi, Counters stats) {
        if (hi - lo <= 1) {
            return;
        }

        int mid = lo + (hi - lo) / 2;
        splitAndMerge(a, aux, lo, mid, stats);
        splitAndMerge(a, aux, mid, hi, stats);

        // Both halves are sorted: adjacent elements suffice to check order.
        if (a[mid - 1] <= a[mid]) {
            stats.skipped++;
            return;  // Zero cross inversions.
        }

        stats.merges++;
        System.arraycopy(a, lo, aux, lo, hi - lo);

        int i = lo;
        int j = mid;

        for (int k = lo; k < hi; k++) {
            if (i >= mid) {
                a[k] = aux[j++];
            } else if (j >= hi) {
                a[k] = aux[i++];
            } else if (aux[i] <= aux[j]) {
                a[k] = aux[i++];  // Prefer left half on ties
            } else {
                a[k] = aux[j++];
                stats.inversions += mid - i;
            }
        }
    }

    private static void show(String label, int[] input) {
        Report report = analyze(input);
        System.out.println(
                label + ": " + Arrays.toString(report.sorted())
                + " | inversions=" + report.inversions()
                + ", merges=" + report.merges()
                + ", skipped=" + report.skipped());
    }

    public static void main(String[] args) {
        int[] original = {8, 4, 2, 1, 3, 1};

        show("Sample", original);
        show("Sorted", new int[]{1, 2, 3, 4, 5, 6});
        show("Reverse", new int[]{5, 4, 3, 2, 1});
        show("Duplicates", new int[]{2, 2, 1, 1});
        show("Extremes",
                new int[]{Integer.MAX_VALUE, Integer.MIN_VALUE, 0});
        show("Empty", new int[]{});
        show("Single", new int[]{42});

        System.out.println(
                "Input unchanged: " + Arrays.toString(original));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac MergeWorkspaceReuse.java
java MergeWorkspaceReuse
```

**Exact stdout:**

```text
Sample: [1, 1, 2, 3, 4, 8] | inversions=12, merges=4, skipped=1
Sorted: [1, 2, 3, 4, 5, 6] | inversions=0, merges=0, skipped=5
Reverse: [1, 2, 3, 4, 5] | inversions=10, merges=4, skipped=0
Duplicates: [1, 1, 2, 2] | inversions=4, merges=1, skipped=2
Extremes: [-2147483648, 0, 2147483647] | inversions=2, merges=1, skipped=1
Empty: [] | inversions=0, merges=0, skipped=0
Single: [42] | inversions=0, merges=0, skipped=0
Input unchanged: [8, 4, 2, 1, 3, 1]
```

### Interpreting Experimental Output

- **Sample:** `12` inversions. Only `4` merges executed and `1` merge was skipped where halves were already ordered.
- **Sorted:** `6` elements; the binary split tree has `5` internal nodes, and all `5` merges were skipped. Inversions `0`; data was cloned once without ever being merged again.
- **Reverse:** reversed length-5 array has the maximum `5 × 4 / 2 = 10` inversions. All `4` combine nodes had to merge.
- **Duplicates:** `[2, 2, 1, 1]` has `4` cross inversions between the two `2`s and two `1`s. Both individual halves are already sorted, so both child merges were skipped, merging only at the root.
- **Extremes:** compares `aux[i] <= aux[j]` directly rather than subtracting two ints that could overflow; inversion count is `2`.
- **Empty/Single:** zero merges since length `≤ 1`; zero inversions.
- **Input unchanged:** original array stays intact thanks to `clone()`.

**Allocation behavior:** each call to `analyze` allocates **one input clone and one `aux` of length `n`** (besides `Report`/`Counters`), and **never allocates subarrays inside `splitAndMerge`**. Multiple calls to `analyze` in the demo create fresh buffers per **run**, rather than sharing a global buffer. That keeps the API predictable and prevents independent operations from unsafely sharing workspace.

## 10. Other Ways to Reduce Combine Cost

### 10.1. Folding Multiple Statistics into One Pass

While merging two sorted slices, you can compute additional statistics that directly leverage sorted order, provided you **prove the update formula**. Counting inversions is the classic example. Similarly, many divide-and-conquer combine steps can accumulate qualifying pairs via two pointers or linear scans instead of nested loops.

Not every statistic folds in for free. If maintaining a statistic costs `O(log n)` per element, combine cost rises accordingly. Re-measure `C(n)` rather than merely assuming "computing during merge is free".

### 10.2. Passing Indices Instead of Slicing Arrays

Instead of:

```java
int[] left = Arrays.copyOfRange(a, 0, mid);
int[] right = Arrays.copyOfRange(a, mid, a.length);
```

pass a **reference to the original array plus bounds** `(lo, mid, hi)`. This eliminates allocation/copying to split data. In Java, arrays have no zero-copy slice views; `Arrays.copyOfRange` always allocates a copy.

When working with other structures (e.g., `List.subList`), understand view semantics, mutation propagation, and access costs. Never assume every view is `O(1)` across all list implementations or safe under concurrent modification.

### 10.3. Alternating Two Buffers (*Ping-Pong Merge Sort*)

A variant can **swap input and output array roles** at alternating recursion levels, avoiding the `a → aux` copy right before merging. The invariant to maintain: at every call, you must know exactly **which array holds the two sorted slices** and **which array receives the output**; base cases must also place elements in the expected array.

This can cut copy bandwidth in some implementations at the expense of trickier invariants and code. Never simply delete `System.arraycopy` from the current implementation while still reading `aux`: `aux` would hold stale or uninitialized data, producing wrong output.

### 10.4. Switching to a Simpler Algorithm for Small Slices

When slice length is small, `insertion sort` has low overhead and exploits nearly sorted runs. One option stops splitting at a constant cutoff (e.g., `16–32` elements), sorts with insertion sort, and still merges at higher levels.

With a fixed threshold, general asymptotic order remains `O(n log n)`, yet function calls and buffer operations drop. Pick the threshold by benchmarking on the target JVM and data; no single cutoff fits every machine.

### 10.5. Switching from Recursive to Bottom-Up

**Bottom-up merge sort** starts from length-1 runs, merging into length-2, then 4, 8, ... across the sequence. It can reuse **one shared buffer** and avoid recursion stack overhead, though you must handle short trailing runs carefully. General runtime remains `O(n log n)`, and auxiliary merge space remains `O(n)`.

For parallel sorting, ranges merged in the same pass must have **disjoint write regions**. Reusing one `aux` remains valid if write ownership is partitioned by slice; never let two tasks write to the same indices.

### 10.6. In-Place Merging: Space vs. Complexity Trade-Offs

**In-place merge** algorithms try to merge with minimal extra space, yet naive variants perform heavy element shifting. For instance, inserting each right-half element into the left half by shifting intervening elements can take **`O(m²)`** work on a slice of length `m`.

Thus "avoiding `aux`" is not automatically better: saving space can **inflate runtime** or complicate proofs and stability. When memory is not tightly constrained, an `O(n)` buffer with linear merging is usually the reliable choice.

## 11. Common Mistakes

1. **Allocating an auxiliary array inside every merge call.** Correct yet creates excessive objects and copying; hoist a shared buffer outside the recursion tree.
2. **Claiming buffer reuse lowers Big-O runtime.** Reuse cuts allocation overhead; merge sort remains `O(n log n)` in general whenever all levels still merge.
3. **Confusing peak memory with total lifetime allocations.** Sequentially created temp arrays are not all live simultaneously; distinguish the two when measuring space.
4. **Forgetting to copy data into `aux` before merging.** If `aux` does not hold both sorted halves, reading `aux` produces corrupt output.
5. **Letting two parallel calls write to overlapping `aux` regions.** A shared buffer is safe only when write slices are disjoint with valid synchronization/ownership.
6. **Checking the merge-skip boundary before sorting both halves.** Two boundary elements cannot prove a whole slice is sorted if its halves are still unsorted.
7. **Using the wrong skip condition:** for ascending order, `a[mid - 1] <= a[mid]` is right once both halves are sorted; flipping the sign skips necessary merges.
8. **Forgetting exhausted `i` or `j` checks.** The merge loop must pull from the remaining half; reading `aux[i]` at `i == mid` or `aux[j]` at `j == hi` goes out of bounds.
9. **Breaking stability on equal keys.** Pick the left half first on equal keys in a stable merge.
10. **Counting inversions with `>=`.** Inversions require strict `a[i] > a[j]`; equal values are **not** inversions.
11. **Adding `1` instead of `mid - i` when taking a smaller right element.** One right element can form inversions with **all** remaining left elements.
12. **Using `int` for inversion counts.** Totals reach `n(n − 1) / 2`; use `long`.
13. **Copying the entire array in every merge.** Copy only the active `[lo, hi)` slice; copying all `n` elements per node bloats data movement dramatically.
14. **Mixing closed and half-open intervals.** The code uses `[lo, hi)`, where `mid` begins the right half and length is `hi − lo`.
15. **Thinking merge skipping skips recursion too.** Both halves must be sorted first to know they join cleanly; already-sorted arrays still traverse the split calls.
16. **Ignoring `clone()` cost when stating memory.** Keeping the input intact allocates both a working copy and `aux`; still `O(n)`, though not "literally one array".
17. **Losing track of data flow in ping-pong buffers.** Swapping read/write roles inconsistently overwrites unread data or leaves output in the wrong array.

## 12. Self-Check Exercises with Answers

**Exercise 1.** Merge sort has `T(n) = 2T(n / 2) + Θ(n)`. If a combine approach uses two nested loops taking `C(n) = Θ(n²)`, what is the total complexity?

**Answer:** With balanced halves, `T(n) = 2T(n / 2) + Θ(n²) = Θ(n²)`. Root combine work is already `Θ(n²)`, and smaller levels sum to the same order.

**Exercise 2.** Why does allocating one length-`n` `aux` array outside recursion not make merge sort `O(n)` time?

**Answer:** Elements still must be read and written during merges at **each** of the `log n` levels, costing `O(n log n)`. One `aux` avoids allocating new arrays, not the merge work itself.

**Exercise 3.** Two sorted halves are `[1, 3, 5]` and `[5, 6, 9]`. Can we skip merging? Does that preserve stability?

**Answer:** Yes, since `5 ≤ 5` at the boundary. Concatenating gives a non-decreasing slice; the `5` from the left half stays ahead of the `5` from the right half, preserving stability.

**Exercise 4.** Given sorted halves `[2, 5, 8]` and `[3, 7]`, how many cross inversions exist?

**Answer:** **`3`**: `(5, 3)`, `(8, 3)`, `(8, 7)`. Picking `3` from right adds `2`; picking `7` from right adds `1`.

**Exercise 5.** How many inversions does `[2, 2, 1, 1]` have? Do the two `2`s form an inversion with each other?

**Answer:** **`4`** inversions, since each `2` precedes both `1`s. Equal `2`s do not form an inversion because the definition requires strict greater-than.

**Exercise 6.** For an ascending input of `n = 6`, how many combine nodes exist in the merge sort tree down to length 1? How many actual merges run with merge skipping?

**Answer:** **`5` combine nodes** in a full binary tree with `6` leaves. Since every boundary is already ordered, actual merges = **`0`** and skipped merges = **`5`**.

**Exercise 7.** Why is sharing one `aux` array safe in sequential merge sort even though parent and children use overlapping index ranges?

**Answer:** Both children complete before the parent begins merging. The parent copies fresh slice data into `aux` and reads from there; no two merges ever overwrite an active region simultaneously. Parallel execution requires slice partitioning/ownership rules.

**Exercise 8.** If the API must sort **without mutating the input array**, what memory does the demo allocate and what is its total space order?

**Answer:** One length-`n` working copy `work`, one length-`n` `aux`, `O(log n)` recursion stack, and `O(1)` counters/`Report`. Total auxiliary space is `O(n)`.

**Exercise 9.** Why accumulate inversions in `long` instead of `int`?

**Answer:** A reversed sequence has `n(n − 1) / 2` inversions, exceeding `2,147,483,647` for large `n`. `long` has a wider range sufficient for any valid Java `int[]` length.

**Exercise 10.** Should you delete `System.arraycopy` to "save a pass" while leaving `aux[i]` and `aux[j]` reads as-is?

**Answer:** No. This merge requires `aux` to hold the **latest copy of `[lo, hi)`**. Deleting the copy without redesigning source/destination roles reads stale or uninitialized data. Avoiding that copy requires a different invariant, such as ping-pong buffering.

## Key Takeaways

To optimize a **divide-and-conquer** algorithm, analyze **`C(n)` in the combine step** before rewriting code. In merge sort, two pointers merge each length-`m` slice in `Θ(m)`. A **single pre-allocated `aux` array passed alongside slice bounds** eliminates wasteful allocations and copies; checking `a[mid − 1] <= a[mid]` **skips merges** when halves are already ordered; and **counting inversions inside merge** avoids a separate `O(n²)` pass. Always distinguish **asymptotic time, allocation count, peak memory, and element movement**. Workspace reuse is safe only when scopes, lifetimes, and write ownership are clearly enforced—especially under recursion or parallelism.
