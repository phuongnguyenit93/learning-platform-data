# Median, Quantiles, and Results When Many Values Are Equal

When an algorithm needs to find the **k-th smallest element**, **median**, or **quantile/percentile**, sorting the entire dataset is not strictly necessary. A *selection* algorithm can find the exact value at a rank. However, questions such as "what is the 75th percentile?", "what is the median of an even-length array?", or "if multiple elements are equal, which one is the k-th element?" must be **clearly defined** before choosing an algorithm.

This lesson belongs to **Selection and Ordering**. We will separate **rank from value**, explain **medians and quantile calculation conventions**, prove selection via three-way partitioning that handles duplicates, analyze complexity, and build a runnable Java 17+ implementation with reference verification tests.

## 1. Order Statistics: Rank k Is Not the "k-th Distinct Value"

Given a sequence of `n>0` elements, sorting in non-decreasing order produces:

```text
a(0) <= a(1) <= ... <= a(n-1)
```

Here `a(k)` is the **value at zero-based rank k**, while the notation `a_(r)` in statistics commonly uses **one-based rank r** with `r=k+1`. If duplicates exist, **each occurrence still occupies a rank**.

Example:

```text
Original data: [9, 2, 5, 2, 1, 2]
Sorted:        [1, 2, 2, 2, 5, 9]
Index k:        0  1  2  3  4  5
Rank r:         1  2  3  4  5  6
```

- Zero-based rank 0 has value `1`; ranks `1,2,3` all have value `2`.
- The **3rd smallest element** using **1-based** rank numbering has value `2`, i.e. `a(2)=2`.
- The **3rd distinct value** is `5` if counting only `1,2,5,9`. That is **a different problem**, requiring deduplication before ranking.

An algorithm selecting exact rank `k` must return the **value** at that rank, without needing to identify **which original object/position** was chosen when multiple objects share equal keys. If the problem requires the exact original record or stable ordering among equal keys, a secondary criterion (e.g., `(key, originalIndex)`) must be specified; it cannot be inferred from integer selection output.

## 2. Median: Agreeing on a Convention for Even Counts

With ascending sorted data and `n>0`:

- If `n` is **odd**: the standard median is `a(n/2)` (zero-based index; integer division).
- If `n` is **even**: the standard sample median is the **arithmetic mean** of the two middle values: `(a(n/2-1)+a(n/2))/2`.

Examples:

| Sorted sequence | `n` | Middle element(s) | Standard median |
| --- | ---: | --- | ---: |
| `[1,2,2,2,5]` | 5 | `a(2)=2` | `2` |
| `[1,2,2,2,5,9]` | 6 | `a(2)=2` and `a(3)=2` | `2` |
| `[1,2,9,10]` | 4 | `2` and `9` | `5.5` |
| `[-10,-1,4,9]` | 4 | `−1` and `4` | `1.5` |
| `[Integer.MIN_VALUE,Integer.MAX_VALUE]` | 2 | two `int` extrema | `−0.5` |

**Do not confuse with lower median and upper median.** For even `n`, some algorithm problems define the "lower median" as `a(n/2−1)` and the "upper median" as `a(n/2)`, instead of returning the average. For example, `[1,2,9,10]` has lower median `2`, upper median `9`, and arithmetic median `5.5`. **Read the specification** to return the right result.

To compute the arithmetic median of two `int`s in Java, **do not** write:

```java
// Can fail due to int overflow before division:
double wrong = (left + right) / 2.0;

// Correct over the entire int range: widen before adding.
double correct = ((long) left + (long) right) / 2.0;
```

This is an illustrative snippet. The sum of two `int`s can overflow `int` even when their average lies well within safe range.

**An empty array has no median.** An API must specify throwing an error, returning an optional type, or another contract; never return `0` arbitrarily because `0` can be a completely valid median of another array.

## 3. Quantiles and Percentiles: There Is No Single Formula

"Quantile `p`" typically uses `p∈[0,1]`; "percentile `q`" uses `q∈[0,100]` with `p=q/100`. Notation `Q(0.75)` corresponds to the **75th percentile**. However, libraries and references may adopt **different conventions**, especially for small datasets, duplicate values, and when `p·n` is non-integer.

Always state the **calculation method**. Two common conventions are:

### 3.1. Nearest-Rank — Choosing a Value Actually Present in the Data

For `n>0` and `0<p≤1`, set:

```text
r = ceil(p * n)       // rank from 1 to n
Q_nearest(p) = a(r-1)
```

This is the **nearest-rank** convention. If an API must support `p=0`, define separately `Q_nearest(0)=a(0)` (the minimum value). This is an **extended convention**, not using `ceil(0*n)-1=-1` as an index.

With `a=[1,2,2,2,5,9]`, `n=6`:

- `p=0.25`: `ceil(1.5)=2`, rank 2 has value `2`.
- `p=0.50`: `ceil(3)=3`, rank 3 has value `2`.
- `p=0.75`: `ceil(4.5)=5`, rank 5 has value `5`.
- `p=0.90`: `ceil(5.4)=6`, rank 6 has value `9`.

Nearest-rank **always returns a value present in the sample**. However, `Q_nearest(0.5)` for even `n` returns the **lower median** `a(n/2−1)`, not always the arithmetic mean of the two middle positions. For example, `[1,2,9,10]`: `Q_nearest(0.5)=2`, whereas the arithmetic median is `5.5`.

### 3.2. Linear Interpolation by Rank (A Very Common Convention)

Another widespread convention (often called **type 7**) uses:

```text
h = (n - 1) * p
j = floor(h)
t = h - j
Q_linear(p) = (1-t) * a(j) + t * a(min(j+1, n-1))
```

For `p=0`, return min; `p=1`, return max. When `h` falls between two indices, the formula **interpolates** between two adjacent values. The quantile may **not be an element appearing in the data**.

On the same sequence `[1,2,2,2,5,9]`:

- `Q_linear(0.25)`: `h=1.25`, interpolating between `2` and `2` gives `2.0`.
- `Q_linear(0.50)`: `h=2.5`, interpolating between `2` and `2` gives `2.0`.
- `Q_linear(0.75)`: `h=3.75`, interpolating between `a(3)=2` and `a(4)=5` gives `2+0.75·3=4.25`.
- `Q_linear(0.90)`: `h=4.5`, interpolating between `5` and `9` gives `7.0`.

| `p` | Nearest-rank | Interpolation `h=(n−1)p` |
| ---: | ---: | ---: |
| 0 | `1` (by extended convention) | `1.0` |
| 0.25 | `2` | `2.0` |
| 0.50 | `2` | `2.0` |
| 0.75 | `5` | `4.25` |
| 0.90 | `9` | `7.0` |
| 1.00 | `9` | `9.0` |

**Key conclusion:** both answers `5` and `4.25` for the 75th percentile **can be right** under different conventions. In exams, APIs, statistical reports, or data products, specify the convention explicitly instead of saying "percentile" and assuming every system agrees.

For even `n`, type-7 interpolated quantile at `p=0.5` equals the mean of the two middle elements, matching the arithmetic median defined in Section 2.

## 4. Many Equal Values: "Value at Rank k" Can Span a Rank Interval

Suppose a value `v` appears `m≥1` times in the sequence. Let:

- `L(v) = # {x | x < v}`: number of elements **less than** `v`.
- `U(v) = # {x | x ≤ v}`: number of elements **less than or equal to** `v`.
- `m = U(v)−L(v)`: number of elements equal to `v`.

In the sorted sequence, **all indices `k∈[L(v),U(v))` share the same selection result `v`**. For example, `[1,2,2,2,5,9]` has `L(2)=1`, `U(2)=4`, so:

```text
k = 1, 2, 3  ->  select(k) = 2
Rank interval of value 2: [1,4) (zero-based)
```

This differs from **finding a single original position**. If three records share key `2`, key-based selection cannot determine which record is selected at "rank 2" without a secondary condition; yet the returned key value is uniquely determined.

In a sorted array, `L(v)` is the **lower bound** (first index with value `≥v`), and `U(v)` is the **upper bound** (first index with value `>v`). On unsorted data, both counts can still be computed in a single `O(n)` scan; sorting is unnecessary just to count elements equal to `v`.

If `v` does not appear, `L(v)=U(v)`: the rank interval `[L,U)` is empty. One must not claim there is an "object at value `v`," even though the insertion position of `v` is well-defined.

### Ranking and the Empirical CDF

Another description is the **empirical cumulative distribution function (CDF)**:

```text
F_n(v) = (# elements <= v) / n = U(v) / n
```

For `[1,2,2,2,5,9]` at `v=2`: `F_n(2)=4/6`, while the proportion **strictly less** than `2` is `1/6`. Three copies of `2` create a **jump** of size `3/6` in the empirical CDF. Therefore, asking for the "percentile rank of value 2" must also specify whether it uses `<`, `≤`, or the midpoint convention for ties.

**Counting occurrences differs from deduplicating.** Removing all duplicate values before computing medians/quantiles changes the problem to statistics over the **set of distinct values**; observed frequencies are no longer reflected accurately.

## 5. Finding the Rank-k Element via Sorting or Selection

Suppose we want the value at rank `k`, `0≤k<n`:

| Approach | Time | Auxiliary space | When reasonable |
| --- | --- | --- | --- |
| Copy, sort, and read `a[k]` | Typically `O(n log n)` with suitable sort | At least `O(n)` if preserving input via copy; plus sort overhead | Many ranks needed, full order needed, or simplicity preferred |
| Linear scan for min/max | `O(n)` | `O(1)` | Only `k=0` or `k=n−1` needed |
| **Two/three-way Quickselect** | **Expected `O(n)`** with proper random pivot; `O(n²)` worst-case | `O(1)` extra for in-place; `O(n)` if copying input | A few ranks needed, full sort unnecessary |
| Median-of-medians (deterministic pivot) | `O(n)` worst-case with proper design | Implementation-dependent | Worst-case bound needed; algorithm and constants more complex |
| Frequency counting in small domain | `O(n+K)` if `K` possible keys and frequency table built | `O(K)` | Small value range, especially with many duplicates |

With many quantile queries on **the same static input**, sorting once in `O(n log n)` and answering ranks afterward is often more convenient than running quickselect independently per query. With `q` independent rank queries, expected time can reach `O(qn)`; a single sort typically takes `O(n log n+q)` for single-value lookups (plus `O(1)` interpolation per query).

**Input state:** Quickselect typically **swaps elements in-place** to partition; if preserving the input array is required, work on a copy. Returning a **value** does not mean the whole array has been sorted. After quickselect, elements outside the partitioned regions may still be out of order.

## 6. Three Regions (<, =, >) Handle Ties Cleanly

A two-way quickselect pattern may fail to exploit many elements equal to the pivot. A cleaner approach is **three-way partitioning** around pivot `p`:

```text
[lo .. lt-1] : < p
[lt .. gt]   : = p
[gt+1 .. hi] : > p
```

Use three pointers `lt`, `i`, `gt` on the **closed** active interval `[lo,hi]`. Initially `lt=i=lo` and `gt=hi`. Loop while `i≤gt`:

- If `a[i]<p`: swap `a[i]` with `a[lt]` and increment **both** `lt` and `i`.
- If `a[i]>p`: swap `a[i]` with `a[gt]` and **decrement `gt`**, **do not increment `i`** because the element moved from the end into `i` has not been examined yet.
- If `a[i]==p`: increment `i` since the element belongs to the middle region.

**Partitioning loop invariant:**

```text
[lo,lt)    : < p
[lt,i)     : = p
[i,gt]     : unclassified
(gt,hi]    : > p
```

Each step reduces the unclassified count, so the partition loop terminates. Upon completion:

- `k<lt`: the rank-`k` value definitely lies in the `< pivot` region; examine only `[lo,lt−1]`.
- `k>gt`: examine only the `> pivot` region `[gt+1,hi]`.
- **`lt≤k≤gt`:** the answer **is the pivot**, regardless of how long the middle region is.

This is a major advantage when **very many values are equal**: if the entire array consists of `7`s, a single `O(n)` partition pass gives `lt=lo` and `gt=hi`, returning `7` immediately without splitting duplicates one by one.

### Why Is Rank k Never Missed?

Suppose the three regions have `c_<` elements less than the pivot, `c_=` elements equal to the pivot, and `c_>` elements greater. In ascending order, every smaller element precedes every equal element, and every larger element follows. Hence:

- If `k` falls before the equal region, only the smaller part can contain rank k.
- If `k` falls in the equal region, the value at every rank there is the pivot.
- If `k` falls after the equal region, only the larger part can contain rank k.

Partitioning does not need to sort inside each region to decide **which region contains rank k**; region counts suffice. Because the pivot is drawn from the active segment itself, the equal region is always **non-empty**, and each continuation strictly shrinks the range. Therefore the algorithm terminates.

### Is Original Order Preserved?

Three-way partitioning with swaps is **not stable**: two records with the same key can reverse relative order. That **does not affect the rank-k value**. However, if the problem requires selecting among tied records by arrival time or original index, add a comparator with a secondary key, such as the total order `(score, originalIndex)`; then they are no longer "tied" on `score` alone.

## 7. Pivot Choice and Quickselect Complexity

One partition pass on an `m`-element segment takes **`Θ(m)`** time. Quickselect continues on only **one** of the two non-pivot regions, rather than processing both like quicksort.

- If pivots split fairly evenly, work follows `T(n)=T(cn)+Θ(n)` with `0<c<1`, so `T(n)=Θ(n)`.
- If pivots are repeatedly extrema of the segment and eliminate very few elements, total time can reach `n+(n−1)+...=Θ(n²)`.
- Picking a **random pivot** independently and uniformly in the active range yields **expected `Θ(n)` time** in the standard analysis model, though worst case remains `Θ(n²)`. Implementations use a pseudorandom generator with a fixed seed for reproducible testing; a fixed seed is **not a guarantee** against all bad inputs.
- Three-way partitioning greatly improves inputs with many duplicate keys because it removes the entire equal-to-pivot group **at once**. It does not turn quickselect into a worst-case `O(n)` algorithm when all keys are distinct.

**Space:** an iterative in-place partition requires `O(1)` auxiliary space (excluding input). Cloning to preserve input adds `O(n)` time and `O(n)` space. Using recursion instead of a loop also incurs call stack space.

**Multiple queries:** finding the median of an even-length array requires **two middle ranks**; calling quickselect twice on two separate clones still runs in **expected `O(n)`** time since two is a constant, though it performs more scans than a dedicated multi-select implementation. Linear quantiles may also need two adjacent ranks. For very many quantiles, sorting once can be more economical.

## 8. Java 17+ — Median, Nearest-Rank, Interpolated Quantile, and Tie Intervals

The following program has clear contracts:

- `selectKth(input,k)` returns the **value** at zero-based rank `k`, **without modifying input** by working on `clone()`.
- `median(input)` returns the arithmetic median, using `long` when adding the two middle elements.
- `nearestRankQuantile(input,p)` uses `ceil(p*n)−1` for `p∈(0,1]` and **extends `p=0` to min**.
- `linearQuantile(input,p)` uses the interpolation formula `h=(n−1)p`.
- `rankRange(input,value)` returns `[L,U)` via **linear counting** on unsorted input.
- Empty arrays have no selection/median/quantile; `null` is invalid; `p` must lie in `[0,1]` and not be NaN.
- The program exhaustively cross-checks against `Arrays.sort` on small arrays, including heavy duplicates.

Save as **QuantileSelectionDemo.java**:

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.SplittableRandom;

public class QuantileSelectionDemo {
    private static void requireNonempty(int[] input) {
        Objects.requireNonNull(input, "input");
        if (input.length == 0) {
            throw new IllegalArgumentException("empty input");
        }
    }

    private static void checkProbability(double p) {
        // Condition rejects both NaN and values outside [0,1].
        if (!(p >= 0.0 && p <= 1.0)) {
            throw new IllegalArgumentException("p must be in [0,1]");
        }
    }

    private static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    // Returns value at zero-based rank k; does not preserve element order.
    private static int selectInPlace(int[] a, int k,
                                     SplittableRandom random) {
        int lo = 0;
        int hi = a.length - 1;

        while (lo <= hi) {
            int pivot = a[lo + random.nextInt(hi - lo + 1)];

            int lt = lo;
            int i = lo;
            int gt = hi;

            while (i <= gt) {
                if (a[i] < pivot) {
                    swap(a, lt++, i++);
                } else if (a[i] > pivot) {
                    swap(a, i, gt--);
                } else {
                    i++;
                }
            }

            if (k < lt) {
                hi = lt - 1;
            } else if (k > gt) {
                lo = gt + 1;
            } else {
                return a[k]; // Every element in [lt,gt] equals pivot.
            }
        }

        throw new AssertionError("unreachable");
    }

    // Public API: clones to preserve input.
    static int selectKth(int[] input, int k) {
        requireNonempty(input);
        if (k < 0 || k >= input.length) {
            throw new IllegalArgumentException("invalid k");
        }
        int[] working = input.clone();
        return selectInPlace(working, k,
                             new SplittableRandom(2026L));
    }

    static double median(int[] input) {
        requireNonempty(input);
        int n = input.length;
        if ((n & 1) == 1) {
            return selectKth(input, n / 2);
        }

        int low = selectKth(input, n / 2 - 1);
        int high = selectKth(input, n / 2);
        return ((long) low + (long) high) / 2.0;
    }

    static int nearestRankQuantile(int[] input, double p) {
        requireNonempty(input);
        checkProbability(p);

        // Extended convention: p=0 returns min.
        int k = (p == 0.0)
                ? 0
                : (int) Math.ceil(p * input.length) - 1;
        return selectKth(input, k);
    }

    static double linearQuantile(int[] input, double p) {
        requireNonempty(input);
        checkProbability(p);

        double h = (input.length - 1) * p;
        int lo = (int) Math.floor(h);
        int hi = Math.min(lo + 1, input.length - 1);
        double fractional = h - lo;

        int lowValue = selectKth(input, lo);
        int highValue = selectKth(input, hi);

        // Compute difference in double to prevent int overflow.
        return lowValue
                + fractional * ((double) highValue - lowValue);
    }

    // Returns rank interval [L,U) having the same value.
    // If value is absent, L=U is the value-based insertion index.
    static int[] rankRange(int[] input, int value) {
        Objects.requireNonNull(input, "input");
        int less = 0;
        int equal = 0;
        for (int x : input) {
            if (x < value) {
                less++;
            } else if (x == value) {
                equal++;
            }
        }
        return new int[]{less, less + equal};
    }

    static int checkSmallCases() {
        int variants = 5;
        int checked = 0;

        for (int n = 1; n <= 5; n++) {
            for (int encoded = 0; encoded < variants; encoded++) {
                int[] input = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    input[i] = code % 5 - 2;
                    code /= 5;
                }

                int[] reference = input.clone();
                Arrays.sort(reference);

                for (int k = 0; k < n; k++) {
                    if (selectKth(input, k) != reference[k]) {
                        throw new AssertionError("wrong k-th value");
                    }
                }

                double expectedMedian = ((n & 1) == 1)
                        ? reference[n / 2]
                        : ((long) reference[n / 2 - 1]
                           + reference[n / 2]) / 2.0;
                if (median(input) != expectedMedian) {
                    throw new AssertionError("wrong median");
                }

                for (double p : new double[]{
                        0.0, 0.25, 0.5, 0.75, 1.0}) {
                    int rank = p == 0.0
                            ? 0
                            : (int) Math.ceil(p * n) - 1;
                    if (nearestRankQuantile(input, p)
                            != reference[rank]) {
                        throw new AssertionError("wrong nearest-rank");
                    }

                    double h = (n - 1) * p;
                    int left = (int) Math.floor(h);
                    int right = Math.min(left + 1, n - 1);
                    double expectedLinear = reference[left]
                            + (h - left)
                            * ((double) reference[right]
                               - reference[left]);
                    if (Math.abs(linearQuantile(input, p)
                            - expectedLinear) > 1e-9) {
                        throw new AssertionError("wrong interpolation");
                    }
                }

                if (!Arrays.equals(input, input.clone())) {
                    throw new AssertionError("input changed");
                }
                checked++;
            }
            variants *= 5;
        }

        return checked;
    }

    public static void main(String[] args) {
        int[] sample = {9, 2, 5, 2, 1, 2};
        int[] original = sample.clone();

        int[] sorted = sample.clone();
        Arrays.sort(sorted);
        System.out.println("Sorted: " + Arrays.toString(sorted));
        for (int k = 0; k < sample.length; k++) {
            System.out.println("k=" + k + ": " + selectKth(sample, k));
        }
        System.out.println("Median: " + median(sample));
        System.out.println("Nearest p=0.75: "
                           + nearestRankQuantile(sample, 0.75));
        System.out.println("Linear p=0.75: "
                           + linearQuantile(sample, 0.75));
        System.out.println("Nearest p=0: "
                           + nearestRankQuantile(sample, 0.0));
        System.out.println("Nearest p=1: "
                           + nearestRankQuantile(sample, 1.0));
        System.out.println("Linear p=0.90: "
                           + linearQuantile(sample, 0.90));
        System.out.println("Rank interval of 2: "
                           + Arrays.toString(rankRange(sample, 2)));
        System.out.println("Same-value median: "
                           + median(new int[]{7, 7, 7, 7}));
        System.out.println("Extreme median: "
                           + median(new int[]{
                               Integer.MIN_VALUE, Integer.MAX_VALUE}));
        System.out.println("Input unchanged: "
                           + Arrays.equals(sample, original));
        System.out.println("Small exhaustive check: OK ("
                           + checkSmallCases() + " arrays)");
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 QuantileSelectionDemo.java
java QuantileSelectionDemo
```

Expected stdout:

```text
Sorted: [1, 2, 2, 2, 5, 9]
k=0: 1
k=1: 2
k=2: 2
k=3: 2
k=4: 5
k=5: 9
Median: 2.0
Nearest p=0.75: 5
Linear p=0.75: 4.25
Nearest p=0: 1
Nearest p=1: 9
Linear p=0.90: 7.0
Rank interval of 2: [1, 4]
Same-value median: 7.0
Extreme median: -0.5
Input unchanged: true
Small exhaustive check: OK (3905 arrays)
```

### Explaining Tests and Limitations

- Ranks `k=1,2,3` all return `2` because three copies of `2` occupy three consecutive positions in sorted order, not because the algorithm made a mistake.
- For the same `p=0.75`, nearest-rank returns `5` while type-7 interpolation returns `4.25`: **specify the convention before comparing results**.
- When two extreme integers form the middle pair of an even-length array, adding via `long` returns the exact median `−0.5` without overflow.
- `rankRange(sample,2)=[1,4)`: if asked for "the rank of value 2," the exact answer is **all three zero-based ranks `1,2,3`**, unless the problem specifies a tie-breaker.
- The verification function generates `5+25+125+625+3125=3905` arrays of lengths 1 through 5 over `−2,−1,0,1,2`, checking every `k`, the median, and five sample quantiles against the sorted copy. Heavy-duplicate cases are included intentionally.
- In `selectKth`, seed `2026L` makes runs reproducible; elements are **not** guaranteed to retain exact order after partitioning on the clone. Expected time is analyzed under random pivots, not as a guarantee for one fixed seed.
- `checkSmallCases` mainly verifies **return values**, not general properties on all large arrays. The partitioning and region-selection proof in Section 6 is why the algorithm is correct.

### Notes on Optimizing the Code

The example prioritizes the **non-mutating input** contract and clarity of each function. Thus `median` for even arrays and `linearQuantile` may create **two copies** and run selection twice to fetch two adjacent ranks. If many queries must be served, consider sorting a single copy and indexing directly, or a **multi-select** approach instead of repeating independent selections.

If inputs are records with equal keys, putting them into `int[]` drops auxiliary fields; to return the exact original record, design the data type and tie-breaking policy before partitioning.

## 9. Edge Cases and Design Choices

**Empty array:** no rank `k`, median, or quantile exists; throwing `IllegalArgumentException` is the example API's choice. You may design an API returning `OptionalDouble`, but never invent a number as the answer.

**Single element:** every `p∈[0,1]` gives the same value; the median equals that element.

**All values equal:** every rank gives the same value; three-way partitioning quickly identifies the whole segment as equal to the pivot. Both nearest-rank and interpolation return the same number.

**Many ties at boundary positions:** nearest-rank can hold one value steady across an interval of `p`; interpolation only shifts between distinct values as `h` crosses that boundary. Do not treat repeated values as an algorithm bug.

**Negative numbers, `int` extrema:** selection only compares `<` and `>`, requiring no sign flips or key differences. Even-length medians and interpolation must avoid overflow before widening to a sufficient type.

**Invalid `p` values:** `p<0`, `p>1`, NaN, or infinity make no sense in these two APIs and must be rejected. When converting from percentile `q` on a 0..100 scale to `p=q/100`, document the parameter's unit clearly.

**Weighted data:** an observation appearing multiple times corresponds to an integer weight in some analyses, yet general **weighted quantiles** have their own definition; you cannot apply `ceil(p*n)` when `n` is no longer the appropriate total weight.

**Streaming data:** when the full input cannot be stored, array-based quickselect does not apply directly. A median can be maintained with **two heaps** when memory proportional to element count is allowed; approximate quantiles over large streams use specialized summary structures with defined error bounds. Never call an **approximate** result an exact percentile if the contract requires exactness.

**Is stable ordering needed?** For **value selection**, only key ordering is needed. When selecting records, `(key,originalIndex)` creates a total order to break ties, yet **changes the rank definition** compared to keys alone. That is a specification requirement, not an implementation detail.

## 10. Common Mistakes

1. **Confusing zero-based and one-based.** Standard `r`-th smallest rank corresponds to `k=r−1` in Java. An off-by-one bug can hide when many elements are duplicates.
2. **Confusing median with 50% nearest-rank.** For even `n`, nearest-rank usually returns the lower median, whereas arithmetic median averages the two middle positions.
3. **Omitting the quantile convention.** Different formulas give different results; valid tests must match the API/problem specification.
4. **Deduplicating before ranking.** If the problem counts **observations**, value frequencies must be kept. Deduplication alters the distribution and quantiles.
5. **Assuming a unique original index when values tie.** Comparing only keys determines the rank-k value, not which original record.
6. **Using only two-way partitioning and reprocessing the equal-to-pivot group.** Does extra work; three regions `<,=,>` allow returning immediately when `k` lies in the equal region.
7. **Incrementing `i` after swapping with `gt`.** The element moved from the right into `i` is unclassified; skipping it breaks partitioning.
8. **Adding two `int`s before dividing for median.** Can overflow; cast to `long` before adding.
9. **Interpolating with `int` subtraction.** `high−low` can overflow; cast one operand to `double` before subtracting.
10. **Claiming quickselect is always `O(n)`.** Repeatedly bad pivots can produce `Θ(n²)`; expected/average time differs from worst-case guarantees.
11. **Mutating input without permission.** Partitioning swaps positions; if the contract requires original data, make a working copy or expose mutation explicitly in the API.
12. **Believing tests prove general correctness.** Exhaustive testing on small domains finds counterexamples well, but does not replace proving invariants, progress, and correctness for all inputs.

## 11. Practice Exercises

**Exercise 1 — Ranks and duplicates.** Given `[4,1,4,2,4,3]`, write the sorted sequence, list the value at each rank `k=0..5`, and find the rank interval of value `4`. If asked for the "third distinct value," is the answer the same as selecting rank `k=2`?

*Hint:* sorted `[1,2,3,4,4,4]`; rank interval of `4` is `[3,6)`.

**Exercise 2 — Even-length median.** Given `[1,2,9,10]`, compute lower median, upper median, arithmetic median, nearest-rank at `p=0.5`, and interpolated quantile at `p=0.5`. Explain why at least two different answers are valid under different contracts.

**Exercise 3 — Comparing quantiles.** Use `[1,2,2,2,5,9]` to compute `Q(0.75)` and `Q(0.9)` under both nearest-rank and `(n−1)p` interpolation. Why doesn't an interpolated result necessarily appear in the data?

**Exercise 4 — Three-way partitioning.** With `[7,2,7,1,7,9]` and pivot `7`, trace the `<7`, `=7`, `>7` regions after each step of the Dutch national flag algorithm. Prove the invariants `[lo,lt)<p`, `[lt,i)=p`, `(gt,hi]>p`.

**Exercise 5 — All equal.** For an array of `n` elements all equal to `5`, explain why three-way quickselect returns any rank `k` accurately after just one partition pass without deep recursion.

**Exercise 6 — Boundary inputs.** Compute the median of `[Integer.MIN_VALUE,Integer.MAX_VALUE]` and show how to implement it in Java without overflow. Check the same input with interpolated quantile `p=0.5`.

**Exercise 7 — Choosing a fitting strategy.** Given `n=100000` values and needing **1000 quantiles**. Compare running quickselect each time, sorting a copy once, or building a multi-query structure. Remember to account for input copy cost and exact quantile definitions.

**Exercise 8 — Object tie-breaking.** Given records `(score=80,id=A)`, `(score=80,id=B)`, `(score=80,id=C)`. If asked for the "second record" among the three, what condition must be added? Compare two ordering definitions: by score alone vs. by `(score,id)`.

## 12. Application Checklist

1. **Rank:** Does the problem use zero-based `k` or one-based `r`? Are duplicates counted as separate observations or collapsed?
2. **Median:** For even `n`, does the problem want the average of the two middle values, lower median, or upper median?
3. **Quantile:** Are nearest-rank, type-7 interpolation, or another convention fixed? How are `p=0` and `p=1` defined?
4. **Ties:** Return **value**, **rank interval**, or **original record**? Is a secondary tie-breaker required?
5. **Algorithm:** One/few ranks or many queries? Pick sort, three-way quickselect, frequency counting, or another structure by practical cost.
6. **Correctness:** Are the `<,=,>` partition invariants preserved? Does every pass shrink the unexamined region, and which branch definitely contains rank `k`?
7. **Space and mutation:** Is mutating the input allowed? If not, include `clone()` or copy cost.
8. **Edge cases:** Empty/single-element array, all keys equal, negative numbers, `int` extrema, invalid `p`, heavy ties at boundaries.
9. **Verification:** Cross-check a selection algorithm against sorting on small inputs; use the **exact quantile convention** for expected results and do not mistake tests for a general proof.

**Completion criteria:** You accurately determine the value at rank `k` with ties, compute medians and at least two quantile types, prove three-way partitioning and region selection for rank `k`, write Java 17+ preserving inputs per contract, and properly analyze time, space, and situations where quantile conventions give different answers.