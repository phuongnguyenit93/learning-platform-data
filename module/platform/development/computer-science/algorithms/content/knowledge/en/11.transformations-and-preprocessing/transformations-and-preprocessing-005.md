# Preprocessing Once for Many Queries

A problem may involve **a large dataset and thousands or millions of questions** over that same dataset. If each query re-scans the entire input, total runtime easily exceeds limits even when the algorithm for *a single question* appears simple.

**Preprocessing once for many queries** is a strategy that invests upfront work to build **auxiliary information** — such as prefix sums, a sorted array, lookup tables, a hash index, a sparse table, or a query tree — and then uses that information to answer questions much faster.

What needs optimization is not the time of a single query in isolation, but **total cost of building the structure + answering all queries + maintaining it when data changes**, within available memory limits.

## 1. Modeling the Problem Before Preprocessing

Suppose we have:

- **n** original data elements.
- **q** queries sent against the same dataset.
- **U** data updates, if any.
- **B(n)** as the time to build the preprocessed structure.
- **Q(n)** as the time to answer one query from the structure.
- **A(n)** as the time for one structure update, if supported.

Approximate total cost:

**Total = B(n) + q × Q(n) + U × A(n)**

Without preprocessing, if each query takes **D(n)**, total time is **q × D(n)**. Preprocessing pays off in time when:

**B(n) + q × Q(n) + U × A(n) < q × D(n)**,

while auxiliary memory and build cost remain acceptable. This is an analytical cost model in the abstract, not an exact millisecond timing predictor.

Questions to answer right from the start:

1. Is the data **static** (unchanging between queries) or **dynamic** (with updates)?
2. Do queries ask for **sums, counts, min/max, existence, order, value ranges, position ranges**, or more complex conditions?
3. Is `q` equal to 1, a few dozen, or millions? Are all queries known upfront for **offline** processing?
4. Can we afford **`O(n)`**, **`O(n log n)`**, **`O(n²)`**, or only `O(1)` extra memory?
5. Do we need to return **values**, **original indices**, **subsets of elements**, or just true/false?
6. Does the aggregation operation have special properties like **associativity, invertibility, or idempotence**?

No single preprocessed structure is optimal for all query types. A prefix sum array does not directly answer range-minimum queries quickly; a min sparse table does not return range sums; a hash index usually does not support order queries.

## 2. Opening Example: Multiple Contiguous Range Sums

Given an integer array:

~~~text
index:  0  1  2  3  4  5
a:      5  1  4  1  7  3
~~~

Suppose we repeatedly ask for the sum **a[l] + a[l+1] + ... + a[r−1]** on the half-open interval **[l,r)**.

### Direct approach: re-sum per query

~~~text
rangeSum(a, l, r):
    answer = 0
    for i = l..r-1:
        answer += a[i]
    return answer
~~~

For a segment of length `k = r−l`, the cost is **O(k)**. If many queries span nearly `n`, worst-case total cost can be **O(qn)**.

### Preprocessing: prefix sums

Build an array `P` of length `n+1`:

**P[0] = 0**

**P[i+1] = P[i] + a[i]**, for `0 ≤ i < n`.

With the data above:

~~~text
a:        [5, 1, 4, 1, 7, 3]
P:     [0, 5, 6, 10, 11, 18, 21]
index:   0  1  2   3   4   5   6
~~~

Define **P[i] = sum of a[0..i)**. Then:

**sum(l,r) = P[r] − P[l]**.

Examples:

- **[1,5)**: `P[5] − P[1] = 18 − 5 =` **13**, which is `1+4+1+7`.
- **[0,6)**: `P[6] − P[0] = 21 − 0 =` **21**.
- **[2,2)**: `P[2] − P[2] =` **0** — an empty range has sum 0.

Costs:

| Task | Without preprocessing | Prefix sum |
| --- | --- | --- |
| Build auxiliary data | None needed | `O(n)` |
| Single query `[l,r)` | `O(r−l)` | **`O(1)`** |
| `q` queries of arbitrary length | Up to `O(qn)` | **`O(n+q)`** including build |
| Auxiliary space | `O(1)` | **`O(n)`** |

### Proving the formula

`P[r]` is the sum of `a[0],...,a[r−1]`. `P[l]` is the sum of `a[0],...,a[l−1]`. Subtracting the two cancels everything before `l`, leaving `a[l],...,a[r−1]`. The formula does not depend on element signs: negatives, positives, and zeros are all valid.

**Important note:** `P` has `n+1` elements and uses half-open ranges **`[l,r)`**. Accessing `P[r]` is valid when **`r = n`**, whereas accessing `a[n]` is invalid. If a problem specifies closed intervals **`[L,R]`**, convert to **`P[R+1] − P[L]`**, only when `0 ≤ L ≤ R < n`.

### Can prefix sums answer min/max queries?

Not directly. Addition has subtraction to **undo** an earlier prefix, whereas from "minimum of the full prefix" and "minimum of a shorter prefix" you cannot deduce the minimum of the remainder via subtraction. For example, two arrays sharing identical prefix minima up to a point can have completely different minima on the queried segment.

Choose structures based on **the operation the query actually requires**, rather than assuming one generic "prefix" handles every question.

## 3. Fundamental Condition: Static vs. Dynamic Data

**Static queries:** build a structure from one version of the data, then query it repeatedly without modifying that version. Prefix sums, sorted arrays, and sparse tables excel here.

**Dynamic queries:** data mutates between queries. Modifying `a[i]` can alter every `P[j]` for `j > i`. Rebuilding a standard prefix sum takes `O(n)` worst-case; the previously built prefix sums are **no longer valid** after an update unless synchronized.

For example, initially `a = [5,1,4,1,7,3]` and `P[5]=18`. If `a[1]` is updated from `1` to `10`, query `[1,5)` should be **22**, not `13`. Using the stale `P` returns the wrong answer.

The right structure depends on the mutation pattern:

- **No updates:** prefix sums with `O(1)` queries are very strong.
- **Point updates, range sum queries:** Fenwick tree (Binary Indexed Tree) or segment tree supports updates and queries in `O(log n)`.
- **Range updates, then queries:** choose lazy propagation, a difference array, or another structure depending on whether queries interleave with updates.
- **Data changing across versions:** recompute indices, keep per-version indices, or use persistent data structures if needed.

Never use a preprocessed table from an **old version** to silently answer queries on a **new version**.

## 4. Preprocessing by Sorting: Searching and Counting by Value

Suppose the initial data is unsorted. If `q` is very large and queries repeatedly ask "how many values equal `x`?" or "how many values lie in `[L,R]`?", you can **sort once**, then use **binary search** per query.

For `a = [5,1,4,1,7,3]`, the sorted array is:

~~~text
sorted = [1, 1, 3, 4, 5, 7]
index      0  1  2  3  4  5
~~~

Definitions:

- **`lowerBound(x)`:** first index `i` where `sorted[i] ≥ x`; returns `n` if none exists.
- **`upperBound(x)`:** first index `i` where `sorted[i] > x`; returns `n` if none exists.

Formulas:

**countEqual(x) = upperBound(x) − lowerBound(x)**

**countInClosedValueRange(L,R) = upperBound(R) − lowerBound(L)** when `L ≤ R`.

Examples:

- `countEqual(1) = 2` because two `1`s sit at indices `0` and `1`.
- `countInClosedValueRange(1,4) = 4` for values `1,1,3,4`.
- `countInClosedValueRange(2,6) = 3` for `3,4,5`.
- If `L > R`, the value range is empty, returning `0`.

**Time:** sorting typically takes `O(n log n)` with an appropriate comparison sort; each lower/upper bound takes `O(log n)`, giving **`O(n log n + q log n)`** total for `q` queries.

**Preserving original positions:** sorting alters order. If original input indices must be returned, store **`(value, originalIndex)`** during sorting or build a value → original-position-list index. The Java code below **clones** data before sorting so the source array remains untouched.

### When to use HashMap instead of sorting?

For queries asking solely about **existence or exact frequency of a single key**:

- One pass builds **`HashMap<value, frequency>`**: expected `O(n)`.
- Each frequency lookup: expected `O(1)`, though hashing does not guarantee worst-case `O(1)` across all inputs and allocates extra memory.
- If asking for **values within a range**, `HashMap` lacks ordering to locate `[L,R]` quickly; a sorted array + two bounds or an ordered structure fits better.

Hash structures store by key and do not preserve original order automatically; if all original indices are needed, the value must be a list of indices, not just a frequency.

## 5. Preprocessing Static Range Min/Max: Sparse Table

Given `n` **immutable** elements, answer many queries:

**min(a[l], ..., a[r−1])** on a **non-empty range `[l,r)`**.

Direct scanning takes `O(r−l)` per query. Prefix sums do not support `min`, so we can build a **sparse table**:

**st[k][i] = min of range `[i, i+2^k)`** whenever the range fits inside the array.

Base case: **`st[0][i] = a[i]`**.

For `k > 0`:

**st[k][i] = min(st[k−1][i], st[k−1][i+2^(k−1)])**.

Because an interval of length `2^k` splits into two consecutive halves of length `2^(k−1)`, the recurrence is valid for `min`.

### Answering a query in O(1)

Let `len = r−l > 0`; choose **`k = floor(log₂ len)`**. Two intervals:

- `[l, l+2^k)`
- `[r−2^k, r)`

both lie inside `[l,r)` and **cover all of `[l,r)`**. They may **overlap** when `len` is not a power of 2.

Because **`min(x,x)=x`** (`min` is *idempotent*), elements covered twice cause no issue:

**rangeMin(l,r) = min(st[k][l], st[k][r−2^k])**.

With `a = [5,1,4,1,7,3]`:

- `min[1,5) = min(1,4,1,7) =` **1**.
- `min[4,6) = min(7,3) =` **3**.
- `min[0,6) =` **1**.

Sparse table costs:

- Build: **`O(n log n)`** time.
- Space: **`O(n log n)`**.
- Static range min/max query: **`O(1)`** once the `log₂` table is built.

**Warning:** never apply the **two overlapping intervals** formula to **sums**, because the overlap would be added twice. For range sums, prefix sums fit better. Sparse tables are also inconvenient for point updates: modifying one element can require rebuilding many dependent table cells.

## 6. Two-Dimensional Prefix Sums: Rectangle Sums

Given a matrix with `R` rows and `C` columns, many queries ask for the sum of cells inside a rectangle. Scanning each rectangle takes `O(height × width)` per query.

Define a 2D prefix sum **`P`** of dimensions `(R+1) × (C+1)`:

**P[r+1][c+1] = A[r][c] + P[r][c+1] + P[r+1][c] − P[r][c]**.

`P[r][c]` is the sum of cells in **`[0,r) × [0,c)`**.

For a half-open rectangle **`[r1,r2) × [c1,c2)`**:

**sumRect = P[r2][c2] − P[r1][c2] − P[r2][c1] + P[r1][c1]**.

Inclusion–exclusion explanation:

1. Take the sum from top-left down to `(r2,c2)`.
2. Subtract rows before `r1`.
3. Subtract columns before `c1`.
4. Add back the intersection that was subtracted twice.

Example:

~~~text
A =
1 2 3
4 5 6
7 8 9
~~~

- Rows `[0,2)`, columns `[1,3)`: `2+3+5+6 =` **16**.
- Rows `[1,3)`, columns `[0,2)`: `4+5+7+8 =` **24**.
- Full matrix: **45**.

Building the table takes `O(RC)` time and `O(RC)` space; each rectangle query takes `O(1)`. Maintain a **consistent boundary convention**. If inputs specify closed coordinates `[r1,r2] × [c1,c2]`, convert to `[r1,r2+1) × [c1,c2+1)` after validating bounds.

## 7. Standalone Runnable Java 17+ Program

The program demonstrates **four preprocessing patterns** on static data:

1. **`PrefixSum`**: multiple positional range sums, `O(1)` per query.
2. **`SortedCounter`**: sort a clone and count by **value**, `O(log n)` per query.
3. **`SparseMin`**: `min` on non-empty positional ranges, `O(1)` per query after `O(n log n)` preprocessing.
4. **`Prefix2D`**: rectangle sums on a matrix, `O(1)` per query.

All indices are **0-based** and ranges are **half-open**. To aid verification, classes validate input boundaries rather than silently returning wrong answers.

~~~java
import java.util.Arrays;
import java.util.Objects;

public class PreprocessManyQueriesDemo {

    static void checkRange(int from, int to, int n) {
        if (from < 0 || to < from || to > n) {
            throw new IndexOutOfBoundsException(
                    "Invalid range [" + from + "," + to + ") for n=" + n);
        }
    }

    static final class PrefixSum {
        private final long[] prefix;

        PrefixSum(int[] a) {
            Objects.requireNonNull(a, "array");
            prefix = new long[a.length + 1];
            for (int i = 0; i < a.length; i++) {
                prefix[i + 1] = prefix[i] + a[i];
            }
        }

        long sum(int from, int to) {
            checkRange(from, to, prefix.length - 1);
            return prefix[to] - prefix[from];
        }
    }

    static final class SortedCounter {
        private final int[] sorted;

        SortedCounter(int[] a) {
            Objects.requireNonNull(a, "array");
            sorted = a.clone();
            Arrays.sort(sorted);
        }

        int[] snapshot() {
            return sorted.clone();
        }

        int lowerBound(int x) {
            int lo = 0;
            int hi = sorted.length;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (sorted[mid] < x) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            return lo;
        }

        int upperBound(int x) {
            int lo = 0;
            int hi = sorted.length;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (sorted[mid] <= x) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            return lo;
        }

        int countEqual(int x) {
            return upperBound(x) - lowerBound(x);
        }

        int countClosedValueRange(int left, int right) {
            if (left > right) {
                return 0;
            }
            return upperBound(right) - lowerBound(left);
        }
    }

    static final class SparseMin {
        private final int n;
        private final int[] log2;
        private final int[][] st;

        SparseMin(int[] a) {
            Objects.requireNonNull(a, "array");
            if (a.length == 0) {
                throw new IllegalArgumentException(
                        "SparseMin requires a non-empty array");
            }
            n = a.length;

            log2 = new int[n + 1];
            for (int i = 2; i <= n; i++) {
                log2[i] = log2[i / 2] + 1;
            }

            st = new int[log2[n] + 1][n];
            System.arraycopy(a, 0, st[0], 0, n);

            for (int k = 1; k < st.length; k++) {
                int len = 1 << k;
                int half = len >> 1;
                for (int i = 0; i + len <= n; i++) {
                    st[k][i] = Math.min(
                            st[k - 1][i],
                            st[k - 1][i + half]);
                }
            }
        }

        int min(int from, int to) {
            checkRange(from, to, n);
            if (from == to) {
                throw new IllegalArgumentException(
                        "Minimum of an empty range is undefined");
            }
            int k = log2[to - from];
            int len = 1 << k;
            return Math.min(st[k][from], st[k][to - len]);
        }
    }

    static final class Prefix2D {
        private final int rows;
        private final int cols;
        private final long[][] prefix;

        Prefix2D(int[][] a) {
            Objects.requireNonNull(a, "matrix");
            rows = a.length;
            cols = (rows == 0) ? 0
                    : Objects.requireNonNull(a[0], "matrix row").length;

            for (int r = 0; r < rows; r++) {
                Objects.requireNonNull(a[r], "matrix row");
                if (a[r].length != cols) {
                    throw new IllegalArgumentException(
                            "Matrix must be rectangular");
                }
            }

            prefix = new long[rows + 1][cols + 1];
            for (int r = 0; r < rows; r++) {
                for (int c = 0; c < cols; c++) {
                    prefix[r + 1][c + 1] = a[r][c]
                            + prefix[r][c + 1]
                            + prefix[r + 1][c]
                            - prefix[r][c];
                }
            }
        }

        long sum(int r1, int r2, int c1, int c2) {
            checkRange(r1, r2, rows);
            checkRange(c1, c2, cols);
            return prefix[r2][c2] - prefix[r1][c2]
                    - prefix[r2][c1] + prefix[r1][c1];
        }
    }

    public static void main(String[] args) {
        int[] data = {5, 1, 4, 1, 7, 3};

        PrefixSum sums = new PrefixSum(data);
        SortedCounter counter = new SortedCounter(data);
        SparseMin mins = new SparseMin(data);

        System.out.println("Original: " + Arrays.toString(data));
        System.out.println("Sum [1,5): " + sums.sum(1, 5));
        System.out.println("Sum [0,6): " + sums.sum(0, 6));

        System.out.println("Sorted: "
                + Arrays.toString(counter.snapshot()));
        System.out.println("Count value 1: " + counter.countEqual(1));
        System.out.println("Count values [1,4]: "
                + counter.countClosedValueRange(1, 4));
        System.out.println("Count values [2,6]: "
                + counter.countClosedValueRange(2, 6));

        System.out.println("Min [1,5): " + mins.min(1, 5));
        System.out.println("Min [4,6): " + mins.min(4, 6));

        int[][] grid = {
                {1, 2, 3},
                {4, 5, 6},
                {7, 8, 9}
        };
        Prefix2D matrixSums = new Prefix2D(grid);

        System.out.println("Rect [0,2)x[1,3): "
                + matrixSums.sum(0, 2, 1, 3));
        System.out.println("Rect [1,3)x[0,2): "
                + matrixSums.sum(1, 3, 0, 2));
        System.out.println("Rect all: "
                + matrixSums.sum(0, 3, 0, 3));
    }
}
~~~

Save the code to **`PreprocessManyQueriesDemo.java`**. Compile and run with **JDK 17+**:

~~~bash
javac PreprocessManyQueriesDemo.java
java PreprocessManyQueriesDemo
~~~

Exact expected output:

~~~text
Original: [5, 1, 4, 1, 7, 3]
Sum [1,5): 13
Sum [0,6): 21
Sorted: [1, 1, 3, 4, 5, 7]
Count value 1: 2
Count values [1,4]: 4
Count values [2,6]: 3
Min [1,5): 1
Min [4,6): 3
Rect [0,2)x[1,3): 16
Rect [1,3)x[0,2): 24
Rect all: 45
~~~

### Detailed Class Breakdown

**`PrefixSum`:** builds a `long` array of length `n+1`. `sum` only subtracts two values without rescanning. Uses `long` because adding many `int`s can exceed `int` range; if true sums exceed `long`, a wider type is still required.

**`SortedCounter`:** uses `a.clone()` and `Arrays.sort` to preserve original data. Each count query performs two binary searches. `upperBound(x)` finds the first element `> x`; `lowerBound(x)` finds the first element `≥ x`. They return the insertion index when no element qualifies, so never index `sorted[n]` when `bound = n`.

**`SparseMin`:** stores minima for power-of-2 length ranges; `log2` chooses `k` in `O(1)`. Queries require **`from < to`**, since the minimum of an empty range is undefined in this example. Only suitable when original data stays unchanged after preprocessing.

**`Prefix2D`:** `O(RC)` preprocessing, reading only four cells from `prefix` per rectangle. Validates that the matrix is **rectangular** (all rows share the same column count), including 0-row/0-column cases. Returns 0 for valid empty rectangles.

**Static nature:** all four classes store a **snapshot of state at construction time**. Modifying `data` or `grid` afterward **does not update** prefixes, sorted copies, the sparse table, or 2D prefixes. To query updated values, rebuild or switch to an updatable structure.

## 8. Choosing a Structure by Query Type

| Query type on static data | Common preprocessing | Build | Per query | Auxiliary space |
| --- | --- | --- | --- | --- |
| Range sum `[l,r)` | Prefix sum | `O(n)` | **`O(1)`** | `O(n)` |
| Range XOR | Prefix XOR | `O(n)` | **`O(1)`** | `O(n)` |
| Count elements matching a fixed predicate in range | Prefix count | `O(n)` | **`O(1)`** | `O(n)` |
| Count elements equal to arbitrary `x` | Frequency `HashMap` | Expected `O(n)` | **Expected `O(1)`** | `O(n)` |
| Exact key existence | `HashSet` | Expected `O(n)` | **Expected `O(1)`** | `O(n)` |
| Count values in `[L,R]` | Sort + lower/upper bound | `O(n log n)` | **`O(log n)`** | `O(n)` if keeping copy |
| Range min/max | Sparse table | `O(n log n)` | **`O(1)`** | `O(n log n)` |
| `R×C` rectangle sum | 2D prefix sum | `O(RC)` | **`O(1)`** | `O(RC)` |
| Multiple rank queries with duplicates | Sorted array + binary search | `O(n log n)` | `O(log n)` | Depends on storage |
| Multiple queries on a static tree | DFS + depth/`tin`/`tout` tables, LCA if needed | Technique-dependent | Technique-dependent | Technique-dependent |

For **prefix XOR**, use `P[i+1] = P[i] XOR a[i]` and answer with `P[r] XOR P[l]`, since XOR cancels itself: `x XOR x = 0`. For **prefix count** of a fixed predicate (e.g., `a[i]` is even), set `P[i+1] = P[i] + (a[i] is even ? 1 : 0)`, then count evens in `[l,r)` via `P[r]−P[l]`.

This table covers typical cases; read exact query constraints before choosing. To count **distinct values** across many ranges `[l,r)`, plain prefix sums, sorted arrays, or a global `HashMap` **are not enough** for `O(1)` answers; that problem requires specialized techniques such as Mo's algorithm (offline), persistent segment trees, or other structures depending on constraints.

## 9. When Queries Interleave with Updates: Choosing a Dynamic Structure

A very common mistake is seeing `O(1)` prefix sums and applying them to a problem with `UPDATE` commands interleaved between `QUERY` commands without addressing structure maintenance.

| Requirement | Structure to consider | Build | Query | Update |
| --- | --- | --- | --- | --- |
| Range sum, no updates | Prefix sum | `O(n)` | `O(1)` | Not efficiently supported |
| Range sum, point update | Fenwick tree | `O(n)` with linear build; also `O(n log n)` | `O(log n)` | `O(log n)` |
| Range sum/min/max, point update | Segment tree | `O(n)` | `O(log n)` | `O(log n)` |
| Range add, range sum query | Segment tree with lazy propagation | `O(n)` | `O(log n)` | `O(log n)` |
| Add to many ranges, then query points (offline) | Difference array | `O(n)` or `O(1)` to prepare | `O(n)` reconstruction then `O(1)` point lookup | `O(1)` per range mark |

**Fenwick tree** is especially concise for prefix sums with point updates; a range sum `[l,r)` computes `prefix(r) − prefix(l)`. Internal Fenwick operations typically use **1-based** indices, even when the external API is 0-based.

**Segment tree** is more general for associative merges such as sum/min/max or multi-field states; in return, implementation is more complex and requires `O(n)` extra space.

**Difference array** handles range-add updates when updates are collected **before** the final values are needed. If range sums or current values are queried repeatedly between updates, an unmaterialized difference array cannot answer every query in `O(1)`.

A handy rule: **the more interleaved updates there are, the more maintenance cost must be treated as part of the problem**, rather than looking only at post-preprocessing query time.

## 10. Preprocessing for Queries on Graphs and Trees

The "process upfront, answer fast later" strategy is not limited to arrays.

### Trees: depth, parent, and LCA

On a **static tree**, a single DFS/BFS can compute:

- **`depth[v]`**: depth of node `v`.
- **`parent[v]`**: immediate parent.
- **`tin`/`tout`**: DFS entry/exit timestamps to test ancestor relationships under a consistent convention.

If many queries ask for **lowest common ancestor (LCA)**, build a **binary lifting** table `up[k][v]` storing the `2^k`-th ancestor of `v`. Typically `O(n log n)` build and `O(log n)` per LCA query after preprocessing. This assumes a fixed tree and root; changing edges or re-rooting invalidates the table.

For two nodes `u,v` in an unweighted tree with known LCA `w`, the number of edges on the path between them is:

**dist(u,v) = depth[u] + depth[v] − 2×depth[w]**.

This is a form of "data transformation upfront" to avoid traversing the path on every query.

### Graphs: shortest paths

If many queries share **the same source `s`** to multiple destinations:

- Unweighted graph: run **BFS from `s` once**, store `dist[v]`; each distance query from `s` to `v` reads `dist[v]` in `O(1)`.
- Graph with **non-negative** weights: run Dijkstra once from `s` (with an appropriate structure) and answer queries from that same source by table lookup.
- If **the source varies across queries**, a single BFS/Dijkstra from `s` cannot answer all sources. Run per source, preprocess multiple sources, or consider all-pairs shortest paths depending on `n`, query count, and weights.

Do not apply standard Dijkstra to negative-weight edges, and do not assume static distance structures remain valid when the graph mutates continuously.

This example shows **query pattern** matters as much as query count: multiple destinations **sharing one source** differ from arbitrary source–destination pairs.

## 11. Memoization, Caching, and Full Preprocessing

Three related concepts that are not identical:

**Precomputation:** proactively computing a table of results or summaries for cases known to be useful before receiving queries.

**Memoization:** computing a state's result only when first requested, then saving it; subsequent requests for the same state read from the cache.

**Caching:** storing full query results or intermediate parts, typically requiring expiration policies, capacity bounds, and invalidation rules when data changes.

For example, an application may have millions of queryable keys while only a small subset is queried repeatedly. Precomputing results for **all** keys can waste too much time and memory; memoizing keys that actually occur makes more sense.

Conversely, given an `n`-element array and `q` arbitrary range-sum queries, prefix sums need **`O(n)`** to cover all ranges compactly, instead of caching each `(l,r)` pair individually, which could reach **`O(n²)`** keys.

Do not equate "cached a few results" with "every query is `O(1)`." Queries **missing from the cache** still need computation; caching also carries lookup, allocation, eviction, and invalidation overhead.

## 12. Break-Even Analysis and Practical Choices

Suppose we must answer `q` queries over `n` elements. If direct evaluation takes up to `O(n)` per query, while preprocessing costs `O(n)` and answers in `O(1)`, total costs are:

- Direct: **`O(qn)`**.
- Prefix sum: **`O(n+q)`**.

For large `q`, the asymptotic advantage is clear. Yet for **`q=1` on a range of length 2**, directly adding two values takes minimal work, whereas building an entire prefix sum scans `n` elements — preprocessing loses.

### Illustrative Quantitative Example

If `n = 100,000` and there are `20,000` range-sum queries of average length `50,000`:

- Direct scanning reads roughly **1,000,000,000 elements** across queries, ignoring CPU cache or compiler optimizations.
- Prefix sums compute roughly **100,000 cumulative sums**, after which each query performs two reads and one subtraction.

This illustrates **operation counts in the model**, not an actual machine benchmark. Real runtime also depends on data layout, CPU, GC, memory bandwidth, and environment.

When choosing `O(n log n)` sorting followed by `O(log n)` lookups, `q` must be large enough to offset the sort cost. For exact-key existence queries, `HashMap`/`HashSet` can be faster on average; for value-range or order queries, sorting has the advantage of boundary-based retrieval.

### Pre-Preprocessing Checklist

1. **Do queries repeat over the same data version?** If every query uses different data, a shared index cannot be reused.
2. **What do queries really ask?** Sum, XOR, min, occurrence count, `k`-th element, value range, or path?
3. **Is data static or updated?** If dynamic, account for update or rebuild cost.
4. **What are `n`, `q`, `U`, and memory limits?** Do not choose an `O(n log n)` sparse table if RAM is insufficient.
5. **Must original indices be preserved?** Sorting alters order; clone or keep mappings as needed.
6. **Range and output conventions?** `[l,r)` or `[l,r]`, empty ranges allowed, duplicate values, and index base?
7. **Overflow risk?** Sums of many `int` elements should usually be stored as `long`.
8. **Reuse one structure or multiple indices?** Mixed workloads may build both prefix sums and sparse tables, but account for total cost.
9. **Are there comparison tests against direct solutions?** For small `n`, brute force is a good oracle to catch boundary errors.
10. **When does the structure expire?** Define clear rebuild or update rules.

## 13. Common Mistakes

- **Looking only at `O(1)` query time while ignoring `O(n)` or `O(n log n)` build time.**
- **Using stale prefix sums after modifying data.** Answers can be silently wrong without errors thrown.
- **Confusing `[l,r)` with `[l,r]`.** Off-by-one at `r` or reading past `a[n]`.
- **Sizing prefix array to `n` instead of `n+1`.** Makes representing ranges starting at 0 and empty ranges awkward.
- **Using `int` for potentially large sums.** Sums of many `int`s can exceed `int` range.
- **Using two overlapping sparse table blocks for addition.** Overlaps get double-counted because addition is not idempotent.
- **Returning sorted array indices as original indices without a mapping.** Post-sort indices are no longer source indices.
- **Forgetting duplicate keys.** `countEqual` must use `upperBound−lowerBound`, not a boolean existence check.
- **Using `HashSet` when occurrence counts are needed.** `HashSet` stores distinct keys only, not frequencies.
- **Claiming `HashMap` is always `O(1)` worst-case.** Expected complexity depends on hashing properties and implementation.
- **Point-updating a prefix sum by editing a single cell `P[i]`.** In fact, many subsequent prefix entries also change.
- **Ignoring the `O(n log n)` space bound of sparse tables.** For very large `n`, memory may exceed limits.
- **Mixing up row/column indices in 2D prefix sums.** Consistently use `[r1,r2)×[c1,c2)` and the inclusion–exclusion formula.
- **Failing to handle empty rectangles, ragged matrices, or out-of-bounds indices.**
- **Caching without an invalidation strategy.** Stale results keep getting served after underlying data or query rules change.
- **Precomputing too many states that may never be queried.** A lazy/memoized strategy can be more economical.
- **Using a single BFS for all source–destination pairs.** A single-source distance table only answers queries starting from that source.

## 14. Practice Exercises and Self-Check Questions

**Question 1.** Given `a = [5,1,4,1,7,3]`, what is the sum of `[2,5)`?  
**Answer:** `4+1+7 =` **12**. With `P=[0,5,6,10,11,18,21]`, compute `P[5]−P[2]=18−6=12`.

**Question 2.** With the same array sorted ascending to `[1,1,3,4,5,7]`, how many values fall in `[2,6]`?  
**Answer:** **3** values: `3,4,5`. Compute `upperBound(6)−lowerBound(2) = 5−2 = 3`.

**Question 3.** To answer many range-minimum queries on an immutable array in `O(1)` after preprocessing, which structure fits?  
**Answer:** **Sparse table** with `min`, `O(n log n)` build and `O(n log n)` space.

**Question 4.** Can two overlapping sparse table intervals be used to compute a sum?  
**Answer:** No; elements in the intersection get counted twice. Static range sums should use **prefix sums**, or disjoint range partitioning if needed.

**Question 5.** If one element changes value after building prefix sums, are queries still accurate?  
**Answer:** Not necessarily. You must update the prefix table completely, rebuild, or use a Fenwick/segment tree supporting updates.

**Question 6.** Given matrix `[[1,2,3],[4,5,6],[7,8,9]]`, what is the sum for rows `[0,2)` and columns `[1,3)`?  
**Answer:** **16** `= 2+3+5+6`.

**Question 7.** Why shouldn't you build prefix sums for a single query of length 2 on a huge array?  
**Answer:** Direct querying only adds 2 elements, while preprocessing scans all `n` elements and takes `O(n)` extra space.

**Question 8.** Given 10,000 distance queries from the same node `s` in an unweighted graph, what is a reasonable approach?  
**Answer:** Run **BFS from `s` once** and store `dist[]`; `s→v` queries simply read `dist[v]`. Re-evaluate if the graph changes or query sources vary.

**Question 9.** To count elements satisfying a fixed predicate across many ranges `[l,r)`, what is a simple structure?  
**Answer:** Build a **prefix count** array counting matching elements up to each position; return `P[r]−P[l]` in `O(1)`.

**Question 10.** Can a hash table storing frequencies of each value answer "how many numbers fall in `[L,R]`" for arbitrary `L,R` in expected `O(1)`?  
**Answer:** Not directly; a hash table does not maintain order for fast summation over a value range. Consider a sorted array + two bounds or an appropriate ordered structure.

## 15. Key Takeaways

**Preprocessing once for many queries** trades **upfront time and memory** for **lower per-query response time**. Success depends on recognizing **repeated question patterns**:

- Static range sums → **prefix sum**, `O(n)` build, `O(1)` query.
- Key counting / value-range counting → **frequency hash** or **sort + binary search**, depending on order needs.
- Static range min/max → **sparse table**, `O(n log n)` build, `O(1)` query.
- Rectangle sums → **2D prefix sum**, `O(RC)` build, `O(1)` query.
- Queries interleaved with updates → **Fenwick tree, segment tree**, or suitable dynamic structure.
- Single-source graph queries or multiple static tree queries → one-time **BFS/DFS and ancestor/distance tables** matching the query scope.

**Decision point:** evaluate **`B(n)+qQ(n)+UA(n)`** across the whole workload rather than looking solely at single-query Big-O; simultaneously preserve range conventions, original data integrity, and structural validity across updates.