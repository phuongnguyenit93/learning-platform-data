# Coordinate Compression and Preserving Order Relations

**Coordinate compression** is a technique that replaces original values—which may be very large, very small, negative, or sparse—with **their ranks in a sorted list of distinct values**. The result is a set of small, contiguous integers convenient for indexing frequency arrays, Fenwick Trees, Segment Trees, and many order-based algorithms.

The central goal **is not shrinking arithmetic magnitudes, but preserving order relations**. Under standard coordinate compression, if `x<y` then the compressed code of `x` is less than that of `y`; if `x=y` then their codes are equal. Conversely, **differences, distances, ratios, and sums of the original values are not preserved**.

Consider the array:

```text
Original values:    [40, -10, 40, 7, -10, 1000000000]
Sorted distinct
values:             [-10, 7, 40, 1000000000]
0-based ranks:        0   1   2       3

Compressed array:   [ 2,  0,  2, 1,   0,       3]
```

The number `1,000,000,000` is huge, yet only **3** distinct values precede it, so it is encoded as `3`. Both occurrences of `40` receive code `2`, and both occurrences of `-10` receive code `0`. The **positions in the original array remain unchanged**; only the value at each position is replaced by its code.

## 1. Exact Definition

Given a sequence `a` of `n` elements. Let `U` be the sequence of **distinct values of `a`**, sorted in strictly increasing order:

\[
U[0]<U[1]<\cdots<U[m-1],\qquad 0\le m\le n.
\]

Define the compression function `rank(x)` for each value `x` present in `U` as the **unique index** `r` such that `U[r]=x`.

Under the **0-based** convention, codes are contiguous from `0` to `m-1`. The compressed sequence is:

\[
c[i]=\operatorname{rank}(a[i]),\quad 0\le i<n.
\]

The array `U` acts as the **decoding dictionary**: from code `r` we recover the original value `U[r]`. Keeping `c` while discarding `U` makes it impossible to uniquely restore original values.

### Preserved Properties

For all values `x,y` belonging to the values registered in `U`:

- **Strict order preservation:** `x<y` if and only if `rank(x)<rank(y)`.
- **Equality preservation:** `x=y` if and only if `rank(x)=rank(y)`.
- **Non-decreasing order preservation:** `x<=y` if and only if `rank(x)<=rank(y)`.
- **Pairwise comparison sign preservation:** `a[i]>a[j]` if and only if `c[i]>c[j]`.
- **Occurrence count preservation:** every position still exists, and duplicates of a value share the same code.
- **Position order preservation:** the element originally at position `i` remains at position `i` in the compressed sequence.

This makes coordinate compression well suited for problems that only require **comparing values or counting elements smaller/greater than others**: inversions, order statistics, LIS, value-based frequency queries, or rank queries.

### Properties That Are Not Preserved

Coordinate compression **is not a linear transformation**:

```text
Original values: [-100, 4, 1000000]
Compressed codes:[   0, 1,       2]

Original distances:
  4 - (-100) = 104
  1000000 - 4 = 999996

Code distances:
  1 - 0 = 1
  2 - 1 = 1
```

Therefore, if a problem asks for **coordinate distances**, **value sums**, **averages**, **interval widths on the number line**, **difference thresholds `x-y>=d`**, or geometric computations depending on true distances, you must not substitute codes directly and compute with them as if arithmetic were preserved.

Compression also loses information about **unrepresented integer positions**: between `U[1]=4` and `U[2]=1000000` lie many integers, whereas in the compressed index space there are only two consecutive codes. If an algorithm needs to measure interval lengths between coordinates, it must refer back to `U` or store interval weights.

## 2. 0-Based vs. 1-Based Conventions and the Role of Array U

Two common indexing schemes:

| Meaning | 0-based | 1-based |
|---|---:|---:|
| Minimum value in `U` | 0 | 1 |
| Second smallest **distinct** value | 1 | 2 |
| Maximum value in `U` | `m-1` | `m` |
| Converting from 0-based code | `r` | `r+1` |
| Converting back to 0-based | `r` | `r-1` |

In Java, arrays use **0-based** indexing. When merely indexing into `U` or using a Segment Tree over `[0,m)`, codes `0..m-1` are natural. With a **Fenwick Tree (Binary Indexed Tree)**, implementations typically use **1-based** indices, so updates after compression should use `rank+1`.

Example:

```text
Original values:  [40, -10, 40, 7, -10, 1000000000]
0-based codes:    [ 2,   0,  2, 1,   0,          3]
Fenwick indices:  [ 3,   1,  3, 2,   1,          4]
```

**Avoid mixing the two systems:** `rank=0` is a valid code for the minimum value, but passing index `0` directly into a Fenwick update loop `index += index & -index` will fail to advance the index and cause an infinite loop. Convert to `rank+1` once at the API boundary.

A naming convention that reduces errors is `zeroBasedRank` and `fenwickIndex`. Avoid naming both `index` without clarification.

### Two Easily Confused Types of Rank

- **Rank of distinct values:** compress each present value to a unique code. For example, `[2,2,5]` compresses to `[0,0,1]`.
- **Rank of each occurrence in the sorted array:** both copies of `2` might occupy ranks `1` and `2` in a three-element list. That is order statistics **with duplicates**, not the coordinate compression encoding rule.

Coordinate compression **does not delete** duplicates from the input sequence. We only deduplicate when building the **dictionary `U`**, then assign codes to all original elements. Having `m<n` is completely normal when data contains duplicates.

## 3. Coordinate Compression Pipeline via Sorting and Deduplication

Given an input array `a`, the classic offline pipeline is:

1. Copy all values of `a` into an array `sorted`; do not modify `a`.
2. Sort `sorted` in ascending order using `Arrays.sort`.
3. Scan the sorted array, **retaining exactly one occurrence** of each value to build `U`.
4. For each `a[i]` in the original array, find its index via `Arrays.binarySearch(U,a[i])` to get `c[i]`.
5. Keep both `U` and `c` if decoding or threshold queries are needed later.

Example with `a=[50,10,50,-2,10]`:

```text
Step 1: copy                  [50, 10, 50, -2, 10]
Step 2: sort                  [-2, 10, 10, 50, 50]
Step 3: unique = U            [-2, 10, 50]
Step 4: assign codes via U    [ 2,  1,  2,  0,  1]
Step 5: keep U for decoding   U[2] = 50, U[0] = -2
```

**Deduplication step invariant:** `sorted[0..write)` always holds the distinct values seen so far in ascending order, and `write` is the count of retained distinct values. When a new value differs from the last retained value, write it to `sorted[write]` and increment `write`. Because the array is sorted, equal values are adjacent, so comparing against the last retained value is sufficient.

**Do not subtract two `int`s to compare order:** if values can be `Integer.MIN_VALUE` or `Integer.MAX_VALUE`, `x-y` can overflow. Use `<`/`>` operators, `Integer.compare`, or the library's binary search.

### Before-and-After Query Comparison

| Query on original values | Equivalent query on codes | Result preserved? |
|---|---|---|
| `x < y` | `rank(x) < rank(y)` | Yes, for `x,y` already in `U` |
| `x == y` | `rank(x) == rank(y)` | Yes |
| `x <= y` | `rank(x) <= rank(y)` | Yes |
| Count `a[i] < a[j]` | Count `c[i] < c[j]` | Yes |
| Find index of maximum element | Find index with maximum code | Yes |
| What is `x-y`? | `rank(x)-rank(y)` | **No** |
| What is `x+y`? | `rank(x)+rank(y)` | **No** |
| How many integers lie between `x` and `y`? | Difference of two codes | **No**: codes only count distinct values present in `U` |

The last row highlights an important mistake: `rank(y)-rank(x)-1` (when `x<y` and both are present) counts **how many distinct dictionary values lie strictly between them**, not all integers between the two original coordinates.

## 4. Lookups When a Query Value Is Not in the Dictionary

A dictionary is built **solely from known data**. If a query `x` **does not appear in `U`**, distinguish three operations:

1. **Exact code lookup `rankOfKnown(x)`:** only valid when `x` belongs to `U`. Otherwise, return a sentinel indicating absence or intentionally throw an exception.
2. **`lowerBound(x)`:** the number of elements in `U` **strictly less than `x`**, which is also the first insertion index maintaining order.
3. **`upperBound(x)`:** the number of elements in `U` **less than or equal to `x`**, i.e., the insertion index after all elements equal to `x`.

Example with `U=[-10,7,40,1000000000]`:

```text
rankOfKnown(7)   = 1
rankOfKnown(39)  = DOES NOT EXIST (39 is not in U)

lowerBound(39)   = 2   (2 values: -10 and 7 < 39)
upperBound(40)   = 3   (3 values: -10, 7, 40 <= 40)
lowerBound(-11)  = 0
upperBound(1000000000) = 4
```

`lowerBound`/`upperBound` results lie in **`0..m`**, so `m` can be a valid return value denoting the position past the end. That is **not a compressed code of a value in `U`** (valid codes are only `0..m-1`).

When counting **occurrences in the original sequence** below a threshold `x`, `lowerBound(x)` only gives the **boundary by distinct values**. You need a frequency array, prefix sums, or a Fenwick Tree over codes to count **multiplicities**. Do not take `lowerBound(x)` directly as the count of original elements satisfying the condition when duplicates exist.

### Adding a New Value After Compression

Suppose `U=[10,50]` yields `10→0`, `50→1`. If `30` is added later, the correct dictionary becomes `[10,30,50]` and `50`'s code changes from `1` to `2`.

Hence, standard coordinate compression is primarily **offline preprocessing**: all values needing to share a common order must be known beforehand. If there are **queries/updates introducing new values**, collect all values from both initial data and planned operations before compressing. If they cannot be known upfront, consider a balanced search tree with order statistics, a dynamically expandable structure, or another approach. Never silently assign a new code at the end for `30`, as that breaks `10<30<50`.

## 5. Complete Java 17+ Program

The following program constructs the dictionary and compressed codes itself with no external dependencies beyond the JDK. It demonstrates:

- Compressing into **0-based** codes in ascending order without mutating the input.
- Converting to **1-based** indices when integrating with a Fenwick Tree.
- Decoding via `U[rank]`, exact code lookup, and `lowerBound`/`upperBound`.
- Applying order preservation to **count inversions** with a Fenwick Tree, handling duplicates properly.

Standard inversion definition: index pairs `i<j` such that `a[i]>a[j]`. A valid compression preserves the count because the comparison condition before and after is equivalent.

Save as **`CoordinateCompressionDemo.java`**:

```java
import java.util.Arrays;

public final class CoordinateCompressionDemo {
    private CoordinateCompressionDemo() {
    }

    static final class Compression {
        private final int[] unique;
        private final int[] ranks;

        private Compression(int[] unique, int[] ranks) {
            this.unique = unique;
            this.ranks = ranks;
        }

        int distinctCount() {
            return unique.length;
        }

        // Returns a copy so callers cannot mutate internal state.
        int[] uniqueValues() {
            return Arrays.copyOf(unique, unique.length);
        }

        int[] zeroBasedRanks() {
            return Arrays.copyOf(ranks, ranks.length);
        }

        int[] oneBasedRanks() {
            int[] oneBased = new int[ranks.length];
            for (int i = 0; i < ranks.length; i++) {
                oneBased[i] = ranks[i] + 1;
            }
            return oneBased;
        }

        // Only accepts values already present in the dictionary.
        int rankOfKnown(int value) {
            int index = Arrays.binarySearch(unique, value);
            if (index < 0) {
                throw new IllegalArgumentException(
                    "value is not in dictionary"
                );
            }
            return index;
        }

        int decode(int zeroBasedRank) {
            if (zeroBasedRank < 0 || zeroBasedRank >= unique.length) {
                throw new IllegalArgumentException(
                    "rank out of range"
                );
            }
            return unique[zeroBasedRank];
        }

        // Count of DISTINCT values strictly less than x; may equal m.
        int lowerBound(int x) {
            int lo = 0;
            int hi = unique.length;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (unique[mid] < x) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            return lo;
        }

        // Count of DISTINCT values less than or equal to x.
        int upperBound(int x) {
            int lo = 0;
            int hi = unique.length;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (unique[mid] <= x) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            return lo;
        }
    }

    // Non-null input; builds strictly increasing dictionary
    // and 0-based codes without modifying the input array.
    static Compression compress(int[] input) {
        if (input == null) {
            throw new IllegalArgumentException(
                "input must not be null"
            );
        }

        int[] sorted = Arrays.copyOf(input, input.length);
        Arrays.sort(sorted);

        int write = 0;
        for (int value : sorted) {
            if (write == 0 || sorted[write - 1] != value) {
                sorted[write] = value;
                write++;
            }
        }

        int[] unique = Arrays.copyOf(sorted, write);
        int[] ranks = new int[input.length];

        for (int i = 0; i < input.length; i++) {
            // input[i] is guaranteed to exist in unique.
            ranks[i] = Arrays.binarySearch(unique, input[i]);
        }
        return new Compression(unique, ranks);
    }

    // Fenwick Tree storing occurrence counts, 1-based indexing.
    static final class Fenwick {
        private final long[] tree;

        private Fenwick(int size) {
            tree = new long[size + 1];
        }

        void add(int oneBasedIndex, long delta) {
            for (int i = oneBasedIndex; i < tree.length; ) {
                tree[i] += delta;
                int step = i & -i;
                // Prevent int overflow when advancing index.
                if (step > tree.length - 1 - i) {
                    break;
                }
                i += step;
            }
        }

        long prefixSum(int oneBasedIndex) {
            long sum = 0L;
            for (int i = oneBasedIndex; i > 0; i -= i & -i) {
                sum += tree[i];
            }
            return sum;
        }
    }

    // Count pairs (i,j) with i<j and a[i]>a[j].
    static long inversionCount(int[] input) {
        Compression compressed = compress(input);
        Fenwick fenwick = new Fenwick(compressed.distinctCount());
        long inversions = 0L;

        // Traversing right to left, Fenwick only stores
        // elements located to the RIGHT of index i.
        for (int i = input.length - 1; i >= 0; i--) {
            int zeroBasedRank = compressed.ranks[i];

            // Strictly smaller values have codes
            // 0..rank-1, matching Fenwick prefix(rank).
            inversions += fenwick.prefixSum(zeroBasedRank);

            // Fenwick indices start at 1.
            fenwick.add(zeroBasedRank + 1, 1L);
        }
        return inversions;
    }

    public static void main(String[] args) {
        int[] data = {
            40, -10, 40, 7, -10, 1_000_000_000
        };
        Compression result = compress(data);

        System.out.println("Original: "
            + Arrays.toString(data));
        System.out.println("Unique: "
            + Arrays.toString(result.uniqueValues()));
        System.out.println("Ranks 0-based: "
            + Arrays.toString(result.zeroBasedRanks()));
        System.out.println("Ranks 1-based: "
            + Arrays.toString(result.oneBasedRanks()));

        System.out.println("Rank of 7: "
            + result.rankOfKnown(7));
        System.out.println("Decode rank 2: "
            + result.decode(2));
        System.out.println("Lower bound 39: "
            + result.lowerBound(39));
        System.out.println("Upper bound 40: "
            + result.upperBound(40));

        try {
            result.rankOfKnown(39);
        } catch (IllegalArgumentException expected) {
            System.out.println("Unknown 39: rejected");
        }

        System.out.println("Inversions sample: "
            + inversionCount(data));
        System.out.println("Inversions duplicates: "
            + inversionCount(new int[] {5, -2, 5, 3, -2}));

        System.out.println("All equal ranks: "
            + Arrays.toString(
                compress(new int[] {8, 8, 8}).zeroBasedRanks()));
        System.out.println("Empty ranks: "
            + Arrays.toString(
                compress(new int[0]).zeroBasedRanks()));
        System.out.println("Extreme ranks: "
            + Arrays.toString(compress(new int[] {
                Integer.MAX_VALUE, Integer.MIN_VALUE,
                0, Integer.MIN_VALUE
            }).zeroBasedRanks()));
    }
}
```

**Compile and run** with JDK 17 or higher:

```bash
javac CoordinateCompressionDemo.java
java CoordinateCompressionDemo
```

**Exact output:**

```text
Original: [40, -10, 40, 7, -10, 1000000000]
Unique: [-10, 7, 40, 1000000000]
Ranks 0-based: [2, 0, 2, 1, 0, 3]
Ranks 1-based: [3, 1, 3, 2, 1, 4]
Rank of 7: 1
Decode rank 2: 40
Lower bound 39: 2
Upper bound 40: 3
Unknown 39: rejected
Inversions sample: 6
Inversions duplicates: 6
All equal ranks: [0, 0, 0]
Empty ranks: []
Extreme ranks: [2, 0, 1, 0]
```

### Explanation of Key Lines

- `unique` is a **strictly increasing** dictionary with no duplicates. `ranks` has the **same length and position order** as the original array.
- Value `40` gets code `2` because exactly two distinct values `-10`, `7` precede it; value `-10` gets code `0` at both occurrences.
- 1-based codes are 0-based codes plus `1`, used as Fenwick Tree indices.
- `rankOfKnown(39)` is rejected because `39` was not registered in `unique`. Yet `lowerBound(39)=2` is valid because two distinct values are less than `39`.
- For `data`, there are `6` inversions by original positions. `inversionCount` counts using the code relation `rank(a[i])>rank(a[j])`, not arithmetic distances between codes.
- `[5,-2,5,3,-2]` has `6` inversions; the two occurrences of `5` share one code yet are recorded by the Fenwick Tree as **two frequency updates** during traversal.
- All values equal to `8` receive code `0`, while **all three original elements retain their three positions**.
- For an empty sequence, both the dictionary and codes are empty. For `Integer.MIN_VALUE` and `Integer.MAX_VALUE`, the algorithm avoids subtraction for comparisons and thus prevents overflow.

### Why Does Fenwick Use `prefixSum(rank)` Instead of `prefixSum(rank+1)`?

In this Fenwick implementation, a value `x` with 0-based code `r` is updated at **1-based index `r+1`**. When at position `i` having processed elements **to the right**, we want to count **only elements strictly less than `a[i]`**.

Those elements have codes `0..r-1`, which correspond to Fenwick indices `1..r`. Thus querying `prefixSum(r)` is right; querying `prefixSum(r+1)` would also include elements **equal to `a[i]`**, overcounting inversions when duplicates exist.

For instance, `[5,5]` has `0` inversions. Querying the prefix up to `5`'s index instead of before it would mistakenly pair the left `5` with its right duplicate.

## 6. Proving Coordinate Compression Preserves Order

We prove the formal property of `rank`.

Because `U` contains **each distinct value exactly once** in **strictly increasing order**, every original value corresponds to a unique index.

**If `x<y`:** since `U` is sorted ascending, `x` must appear before `y`; hence `rank(x)<rank(y)`.

**If `rank(x)<rank(y)`:** a smaller index in a strictly increasing sequence has a smaller value, so `U[rank(x)]<U[rank(y)]`, meaning `x<y`.

**If `x=y`:** because there is only one slot per distinct value, both receive the same code. Conversely, equal codes decode to the same element of `U`, so the original values are equal.

These three statements cover all comparisons `<`, `==`, `>`, and consequently `<=`, `>=`. In particular, for all positions `i,j`:

\[
a[i]>a[j]\iff c[i]>c[j].
\]

**Corollary:** inversion counts, comparison-based increasing/decreasing pair counts, distinct rank lookups, and positions of minimum/maximum values are all preserved. If an algorithm depends **solely** on comparison outcomes and occurrence counts, replacing values with codes does not change its logical output.

**Limitation:** compression is neither an **isometry** nor addition/subtraction-preserving. For example, `x=7` and `y=40` satisfy `y-x=33`, yet their codes differ by only `1`. Using `rank(y)-rank(x)` to infer `33` is a conceptual error, not merely an implementation bug.

### Why Not Compress Using an Arbitrary Hash?

A `HashMap` assigning codes in **order of encounter** could yield:

```text
Data:                 [40, -10, 7]
Order-of-encounter:   [ 0,   1, 2]
```

Here `40 > -10` yet `0 < 1`, **inverting the order relation**. Giving each value a distinct code is insufficient; coordinate compression requires **ranks by sorted value**. You may use a `HashMap<Integer,Integer>` for **fast lookup** from value to code **after sorting and assigning codes properly**; never use HashMap iteration order or input order as the code order.

## 7. Complexity and Implementation Choices

Suppose the array has `n` elements and `m` distinct values (`0<=m<=n`).

| Step | Time | Space |
|---|---|---|
| Copy array and sort ascending | `O(n log n)` with standard comparison sort | `O(n)` for copy, plus internal sort overhead |
| Deduplicate from sorted array | `O(n)` | `O(m)` if allocating separate `U` |
| Find codes for `n` elements via binary search on `U` | `O(n log m)` if `m>=2` | `O(n)` for code array |
| **Entire offline compression as in example** | **`O(n log n)`** | **`O(n)`** |
| Exact code lookup, decoding | `O(log m)` / `O(1)` | `O(1)` |
| `lowerBound/upperBound` on `U` | `O(log m)` if `m>=2` | `O(1)` |
| Single Fenwick pass after compression | `O(n log m)` | `O(m)` |

When `m=0` or `m=1`, lookup step counts are constant; do not treat `log 0` as a meaningful cost.

If very frequent exact lookups are required, you can build an additional `HashMap<Integer,Integer>` mapping each `U[r]` to `r`, providing **expected `O(1)`** exact lookup for known values. However, `lowerBound` and `upperBound` still need a structure maintaining **value order**, such as the sorted array `U`. The binary-search approach is simpler, needs no hash table, and bounds lookups at `O(log m)`.

### When Does Compression Save Memory?

Suppose values are customer IDs from `-2,000,000,000` to `+2,000,000,000`, yet the sequence only has a few thousand distinct values. Allocating a frequency array indexed by **original values** is both impractical and problematic for negative indices. Compressing into `0..m-1` lets us allocate an array of length `m` instead of depending on a gigantic numeric domain.

For workloads with tens of millions of queries, the **initial preprocessing cost** can be amortized by later operations using a compact index domain suitable for Fenwick Trees, Segment Trees, or counting arrays. Nonetheless, compression itself **does not eliminate the `O(n log n)` preprocessing** and does not automatically make every query `O(1)`; query cost depends on the data structure used afterward.

## 8. Applications and Choosing Compression Coordinates

### 8.1. Counting Inversions

To count pairs `i<j` with `a[i]>a[j]`, compression exactly preserves the `>` comparison. A Fenwick Tree tracks occurrence counts by code; traverse right to left, query the count of elements with smaller codes, then update the current code. Time is `O(n log n)` including preprocessing, space is `O(n)`.

### 8.2. Counting Elements Below a Threshold

Given dictionary `U` and frequency array `freq[r]`, to count occurrences of values **strictly less than `x`**, compute:

\[
b=\operatorname{lowerBound}(x),\qquad
\text{answer}=\sum_{r=0}^{b-1}freq[r].
\]

For **less than or equal to `x`**, replace `b` with `upperBound(x)`. Both formulas work even when `x` **does not appear** in `U`.

Note: `b` is the number of **distinct values** below the threshold; the sum of `freq` is the number of **original elements including duplicates**.

### 8.3. Longest Increasing Subsequence (LIS) and Order Statistics

When handling **strictly increasing `a[j]<a[i]`**, replace with `rank(a[j])<rank(a[i])`. When handling **non-decreasing `a[j]<=a[i]`**, replace with `rank(a[j])<=rank(a[i])`. The two cases differ on duplicate values; compression does not erase that distinction. With a Segment Tree or Fenwick Tree storing DP values, querying `<` vs. `<=` determines the index boundary queried.

### 8.4. Coordinate Intervals and Sweep Line

In geometry or event-sweep problems, we often only need to process **coordinate landmarks that appear**. Compression keeps arrays/Segment Trees compact in index space. However, when computing **covered length**, you must use `U[r+1]-U[r]` (in a sufficiently wide numeric type), **never** `(r+1)-r=1`.

Some problems require representing **gaps between landmarks**, such as opening/closing cells on an integer axis. In that case, you may need to compress boundary points, adjacent coordinates, or **inter-landmark segments** depending on closed/half-open interval conventions. Adding `x+1` must be checked for overflow if `x` can reach type limits.

### 8.5. Offline Queries with Updates

If all operations are given upfront, collect values appearing in updates as well as query thresholds needing exact codes before compressing. For thresholds used only in `<`/`<=` comparisons, adding them to `U` is sometimes unnecessary thanks to `lowerBound`/`upperBound`. However, **values inserted into the frequency structure** must have exact codes; they must exist in the dictionary from the start or be supported by a dynamic rebuild mechanism.

## 9. Common Mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Assigning codes in order of appearance | Codes may not increase with values | Sort **distinct values** before assigning codes |
| Not deduplicating when building the dictionary | One value gets multiple indices, breaking `rank` uniqueness | Scan sorted array and keep one copy per value |
| Deduplicating directly in the **original sequence** | Loses positions and occurrence counts needed by the problem | Only deduplicate when constructing dictionary `U` |
| Using codes as arithmetic values to compute sums/differences | Does not preserve distances or magnitudes | Compute on original values or decode via `U` |
| Mixing 0-based ranks with 1-based Fenwick indices | Produces wrong results or infinite loop at index 0 | `fenwickIndex=rank+1`, standardized at the API boundary |
| Querying Fenwick `prefixSum(rank+1)` to count **strictly smaller** values | Includes equal elements in the count | Use `prefixSum(rank)` |
| Calling `Arrays.binarySearch` and using a negative result as a code | Value is absent from the dictionary | Check return value; use lower/upper bound for thresholds |
| Treating `lowerBound(x)` as the count of duplicates `< x` | Only counts distinct values, not occurrences | Sum frequencies of codes before the boundary |
| Inserting new values without updating old ranks | Breaks order preservation when values fall in between | Collect values offline or use a dynamic structure |
| Using `a-b` as a comparator | Overflows `int` on extreme values | Use `Integer.compare(a,b)` |
| Forgetting to store `U` when decoding is needed | Codes alone cannot recover original values | Store the sorted distinct-values array |
| Using `x+1` on `Integer.MAX_VALUE` when adding boundary coordinates | Overflows to negative | Widen type before adding, validate bounds |
| Confusing distinct rank with `k`-th smallest element counting duplicates | Wrong when duplicates exist | Verify rank convention and use frequencies accordingly |

## 10. Testing Invariants

You should verify not just a single example output, but mandatory invariants:

1. **Dictionary:** `U` is strictly increasing, and every original value appears exactly once in `U`.
2. **Decoding:** for all `i`, `U[c[i]]==a[i]`.
3. **Relation preservation:** for every pair `i,j` on small datasets, the comparison sign between `a[i]` and `a[j]` equals that between `c[i]` and `c[j]`.
4. **Duplicate preservation:** `a[i]==a[j]` if and only if `c[i]==c[j]`.
5. **Boundaries:** empty array, single element, all equal elements, alternating positive/negative, already increasing, already decreasing.
6. **Extreme values:** `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, `0`, and adjacent values.
7. **Thresholds absent from `U`:** test `lowerBound`/`upperBound` below minimum, between two values, and above maximum.
8. **Fenwick application:** compare inversion count via compression against an `O(n²)` brute-force method on small arrays, including heavy duplicates.

A randomized test suite can generate arrays of length `0..50` with values from a small range to force many duplicates; compare `compress` and `inversionCount` against a slow, obvious reference. **The proof of order preservation** remains the general foundation, while testing catches implementation, indexing, and overflow bugs.

## 11. Practice Exercises

**Exercise 1 — Basic compression.** Given `[100,-7,100,0,-7,8]`. Write dictionary `U` and the 0-based compressed sequence.

*Reference answer:* `U=[-7,0,8,100]`; compressed sequence is `[3,0,3,1,0,2]`. Positions remain unchanged.

**Exercise 2 — Distinguishing two indexing schemes.** Given `U=[-7,0,8,100]`, what is the 0-based code of `8` and what Fenwick index does it use?

*Answer:* code `2`, Fenwick index `3`.

**Exercise 3 — Querying an absent value.** Given `U=[-10,7,40,1000000000]`, compute `lowerBound(39)`, `upperBound(7)`, and explain why `rankOfKnown(39)=2` must not be returned.

*Answer:* `lowerBound(39)=2`, `upperBound(7)=2`. Value `39` is not in the dictionary; `2` is an **insertion position**, not an existing code for `39`.

**Exercise 4 — Comparison preserved, length not preserved.** Given `x=-100`, `y=4`, `z=1000000`. Why is `rank(z)-rank(y)=1` while `z-y` is huge?

*Hint:* `rank` only counts **how many distinct landmarks precede a value**, not arithmetic distance.

**Exercise 5 — Counting inversions.** Given `a=[5,-2,5,3,-2]`. Find the 0-based compressed sequence and count pairs `i<j` with `a[i]>a[j]`.

*Answer:* `U=[-2,3,5]`, compressed sequence `[2,0,2,1,0]`, inversion count **`6`**. Counting by codes must still give `6`.

**Exercise 6 — Threshold including duplicates.** Given `[2,2,5,9,9,9]`, dictionary `U=[2,5,9]`. How many original elements are `<=5`? How many **distinct values** are `<=5`?

*Answer:* **3** occurrences (`2,2,5`), but only **2** distinct values (`2,5`). `upperBound(5)=2` only returns the second kind of answer; counting occurrences requires summing `freq[0]+freq[1]=2+1=3`.

**Exercise 7 — Dynamic data.** Initial dictionary `U=[10,50]`, then `30` arrives. Explain why we cannot arbitrarily assign `30→2` and still claim compression preserves order.

*Answer:* because `10<30<50`, yet the new code `2` is greater than `50`'s code `1`; we must rebuild `U=[10,30,50]` or use an appropriate dynamic order design.

**Exercise 8 — Geometric interval.** Two coordinates `x=10`, `y=1,000,010` are compressed to `0` and `1`. If an algorithm needs the true length of `[x,y)`, what must it return?

*Answer:* the true length is `1,000,000` units, not `1`; take the dictionary value difference `U[1]-U[0]` in a suitable numeric type.

## Key Takeaways

**Coordinate compression = sort distinct values, assign contiguous ranks, and replace each original element with its corresponding rank.** It completely preserves **`<`, `>`, `==`, `<=`, and `>=`** among dictionary values, while **not preserving distances and addition/subtraction**. The code array preserves the length, positions, and occurrence counts of the original sequence.

Before compressing, verify whether the problem needs **only order or arithmetic length**, whether **duplicates** exist, whether ranks are **0-based or 1-based**, and whether **new values arrive after preprocessing**. When integrating with Fenwick/Segment Trees, `lowerBound`/`upperBound` boundaries and `+1` index offsets must be defined consistently. That is what lets this technique turn a huge value range into a compact index range **without breaking order relations**.
