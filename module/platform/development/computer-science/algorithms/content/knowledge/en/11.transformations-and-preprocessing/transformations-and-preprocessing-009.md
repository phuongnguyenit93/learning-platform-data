# Transforming Intervals, Value Domains, and Input Structures

## Learning Objectives

When solving algorithmic problems, the right preprocessing step can turn an awkward problem into one that is easy to prove and implement. This lesson focuses on three closely related types of transformations:

1. **Interval transformations:** changing indexing conventions, closed vs. half-open intervals, and normalizing range queries and range updates.
2. **Value domain transformations:** compressing sparse coordinates/values, mapping keys to small indices while preserving order, and handling boundaries of very large intervals.
3. **Input structure transformations:** converting data from an input-friendly format into a processing-friendly format, such as edge lists to adjacency lists, 2D grids to 1D indices, or operation lists to ordered events.

After this lesson, you will be able to select appropriate transformations, state transformation invariants and validity conditions, control information loss, analyze preprocessing costs, and use **Java 17+** examples to apply prefix sums, difference arrays, coordinate compression, and graph structure conversion.

## 1. Why Transform Before Solving?

Suppose a program receives many sum queries over contiguous array segments. Recomputing each segment's sum takes linear time in the segment's length per query. Yet by **preprocessing prefix sums**, many queries can be answered with two lookups and one subtraction.

Suppose the data consists of millions of coordinates ranging from `-10^9` to `10^9`, while only a few thousand distinct values actually appear. Allocating an array across the entire domain is infeasible. We can **compress values** into contiguous indices from `0` to the number of distinct values minus one.

Suppose graph input arrives as edges `(u,v)`, while BFS needs fast access to every neighbor of `u`. Converting an **edge list** into an **adjacency list** avoids scanning the whole edge list every time a vertex is visited.

| Input form | Useful form after preprocessing | Primary benefit |
| --- | --- | --- |
| Array with many range-sum queries | Prefix sum array | Fast range queries |
| Many range-add updates, final array needed at the end | Difference array | Records each update at only two endpoints |
| Very large coordinates with few actual coordinates | Sorted, deduplicated coordinate list + rank map | Uses a small array sized by distinct values |
| Many intervals on a wide number line | Start/end landmarks, events, and inter-landmark segments | Sweeps change points rather than iterating over every point |
| Graph edge list | Adjacency list or adjacency matrix | Optimizes neighbor access for the problem type |
| Two-dimensional grid | 2D prefix sums or 1D index mapping | Supports rectangle queries / linear storage |

**Principle:** a transformation must serve the operations that follow. Transforming input multiple times does not automatically make an algorithm faster; preprocessing cost, memory, and mapping correctness must be evaluated together.

## 2. Normalizing Intervals and Indices

A large share of algorithmic bugs stem not from advanced formulas, but from failing to unify **where indices start** and **which boundaries are included**.

### 2.1. Closed, half-open, and empty intervals

For integer indices:

- `[L,R]` is a **closed interval**, including both `L` and `R`. If `L≤R`, the count of positions is `R-L+1`.
- `[L,R)` is a **half-open interval**, including `L` and excluding `R`. If `L≤R`, the count of positions is `R-L`.
- `(L,R]` excludes `L` and includes `R`; over integer indices this converts to `[L+1,R+1)` if adding `1` does not overflow.
- `[L,R)` with `L=R` is **empty**; `[L,L]` over integers is **a single point**.

For a Java array of length `n`, a convenient convention is:

\[
0\le L\le R\le n,\qquad [L,R).
\]

Then the start of the array is `0`, the end is `n`, and **we never need to access `a[n]`**. Segment length always equals `R-L`, even for empty segments.

Example with array `a=[3,1,4,1,5]`:

| Intent | Index form | Selected elements | Length |
| --- | --- | --- | ---: |
| Indices 1 through 3 inclusive | `[1,3]` | `[1,4,1]` | 3 |
| Same segment in half-open form | `[1,4)` | `[1,4,1]` | 3 |
| From start through end | `[0,5)` | `[3,1,4,1,5]` | 5 |
| No elements at position 2 | `[2,2)` | `[]` | 0 |
| Only element at index 2 | `[2,3)` | `[4]` | 1 |

**Key rule for integer index domains:**

\[
[L,R]\longleftrightarrow[L,R+1).
\]

However, control numeric types when computing `R+1`. If `R` can be `Integer.MAX_VALUE`, `R+1` evaluated in `int` overflows; use `(long)R+1L` before adding. If the domain already uses `long` up to `Long.MAX_VALUE`, `R+1` cannot be represented in `long`; use another boundary convention, a wider type, or an explicit sentinel.

**Never mechanically apply `[L,R]→[L,R+1)` to intervals over real numbers.** Over reals, `[2,5]` and `[2,6)` are different sets. Adding `1` only makes sense for converting an interval of **discrete integer points** to a half-open representation of the exact same set of integers.

### 2.2. Converting from 1-based to 0-based

Some problems index positions from **1 to `n`**, whereas Java arrays use **0 to `n-1`**. To sum from 1-based position `p` to `q` inclusive, the corresponding segment in a 0-based array is:

\[
[p-1,\;q).
\]

For instance, with `a=[3,1,4,1,5]`, a query for "positions 2 to 4" (1-based) selects `1,4,1`. After converting to 0-based half-open form, use `[1,4)`. Both conventions select the exact same elements when converted properly.

**Common mistake:** converting both bounds by subtracting `1` and still using `[L,R)`, which drops the last element; or incrementing the right endpoint by `1` twice.

### 2.3. Normalize right at the input boundary

A clean API design typically:

1. Reads the convention from the problem statement/input format.
2. Validates `0≤L≤R≤n` after conversion.
3. Stores a **single internal convention**, such as half-open `[L,R)`.
4. Converts back on output only if the caller requires another convention.

Do not let one method take closed intervals while another silently assumes half-open without stating it in the name or contract.

## 3. Prefix Sums: Turning Range-Sum Queries into Subtraction

Given an array `a` of `n` elements, define a prefix sum array `prefix` of length `n+1`:

\[
prefix[0]=0,\qquad
prefix[i+1]=prefix[i]+a[i],\quad 0\le i<n.
\]

Thus `prefix[i]` is the sum of the half-open prefix `a[0..i)`. The sum of `[L,R)` is:

\[
\operatorname{sum}(L,R)=prefix[R]-prefix[L].
\]

**Reasoning:** `prefix[R]` holds the sum from `0` to `R-1`; `prefix[L]` holds the sum from `0` to `L-1`. Taking the difference cancels the portion before `L`, leaving elements `L` through `R-1`.

Example:

```text
a:       [3, 1, 4, 1, 5]
prefix:  [0, 3, 4, 8, 9, 14]
             |        |
sum [1,4) = prefix[4] - prefix[1] = 9 - 3 = 6
```

There are two cost components:

- **Preprocessing:** `O(n)` time and `O(n)` space.
- **Each range-sum query:** `O(1)` time after preprocessing.

For `q` queries on an **immutable** array, total time is `O(n+q)`, instead of up to `O(nq)` when re-summing a long range each time.

### 3.1. Invariant of prefix sums

After filling `prefix[i]`:

\[
prefix[i]=\sum_{j=0}^{i-1}a[j].
\]

Base case `prefix[0]=0` matches the empty sum. The inductive step adds `a[i]` to `prefix[i]` to obtain `prefix[i+1]`. Hence the range formula is exact.

**Note:** prefix sums handle sum queries on **static** arrays well, but frequent element updates alter subsequent prefix sums. With interleaved updates and queries, a Fenwick tree or segment tree may be needed instead of rebuilding prefixes.

### 3.2. 2D prefix sums for rectangle queries

For a `rows×cols` matrix, build an array `P` of size `(rows+1)×(cols+1)` with:

\[
P[r+1][c+1]=A[r][c]+P[r][c+1]+P[r+1][c]-P[r][c].
\]

The sum of a half-open rectangle with top-left `(r_1,c_1)` and exclusive bottom-right `(r_2,c_2)` is:

\[
P[r_2][c_2]-P[r_1][c_2]-P[r_2][c_1]+P[r_1][c_1].
\]

This applies the exact same boundary normalization principle, extended from one dimension to two. Building 2D prefix sums takes `O(rows×cols)`, and each rectangle query takes `O(1)` once the table is built.

## 4. Difference Arrays: Turning Range Updates into Two Boundary Edits

When there are many operations to "**add `d` to every element in a range**" and only the final result after all updates is needed, a difference array is a very effective preprocessing tool.

To add `d` to the half-open range `[L,R)`, instead of adding to every element, record:

```text
diff[L] += d
diff[R] -= d
```

After processing all updates, scan the prefix sums of `diff` to recover the net change at each position.

**Why is this right?** At index `i`, the sum of events in `diff[0..i]` includes `+d` once `i` passes `L` and includes `-d` once `i` reaches `R`. Thus the update contributes only for `L≤i<R`.

If the input specifies **closed `[L,R]`**, convert to `[L,R+1)`. For an array of length `n`, size `diff` to **`n+1` slots** so that an event at `R+1=n` writes validly.

### Example

Original array:

```text
a = [3, 1, 4, 1, 5]
```

Two updates, 0-based and **closed intervals**:

1. Add `2` to `[1,3]`.
2. Subtract `1` from `[0,0]`.

Record into a size `n+1` difference array:

```text
Initial:        diff = [ 0, 0, 0, 0, 0, 0]
Add 2 [1,3]:    diff = [ 0, 2, 0, 0,-2, 0]
Sub 1 [0,0]:    diff = [-1, 3, 0, 0,-2, 0]
```

Scanning cumulative sums of `diff` for indices `0..4` produces `[-1,2,2,2,0]`. Adding to the original array gives:

```text
Result = [2, 3, 6, 3, 5]
```

With `q` range updates, if we only need to **materialize the result once at the end**, total cost is `O(n+q)` time and `O(n)` space. If values or range sums must be read **immediately after each update**, a plain difference array cannot answer those online queries in `O(1)`: another data structure or reprocessing step is needed.

### 4.1. Invariant and limits

Each update contributes exactly one start event and one end event. While scanning `diff`, `active` equals the sum of updates currently in effect at the current index. Hence the final value at cell `i` is `a[i]+active`.

Update counts or values `d` can be large, or elements may lie near `int` limits. In Java, use `long` for prefix sums and differences if totals can exceed `int`; also define clear behavior if true sums exceed `long`.

## 5. Huge Value Domains with Sparse Data

Suppose a sequence contains only:

```text
[1_000_000_000, -5, 1_000_000_000, 7]
```

Using **values** directly as array indices causes problems:

- Negative values exist.
- The span from min to max is enormous.
- Only **three distinct values** exist across a span of over a billion units.

For problems needing only **relative order** comparisons, apply **value compression / coordinate compression**:

1. Copy all values.
2. Sort the copy in ascending order.
3. Deduplicate to form `unique`.
4. Map each value `x` to its position in `unique`, called `rank(x)`.

```text
Sorted unique: [-5, 7, 1_000_000_000]
rank:            0  1        2

input: [1_000_000_000, -5, 1_000_000_000, 7]
ranks: [2, 0, 2, 1]
```

What is **preserved**:

\[
x<y\quad\Longleftrightarrow\quad rank(x)<rank(y)
\]

for values within the compressed set, and:

\[
x=y\quad\Longleftrightarrow\quad rank(x)=rank(y).
\]

Thus the number of distinct values, ordering, and key equality are preserved. Ranks can index Fenwick trees, segment trees, frequency arrays, or counting tables.

**What is not preserved:** arithmetic distance between values. In the example, `7-(-5)=12`, whereas `rank(7)-rank(-5)=1`. Therefore, **you cannot subtract ranks to compute true length, distance, coordinate sums, or area**, unless the calculation is intentionally defined in rank space.

### 5.1. Compression cost

Given `n` elements and `u` distinct values (`u≤n`):

- Copy and sort: `O(n log n)` time.
- Deduplicate: `O(n)`.
- Map each element via binary search on `unique`: `O(n log u)`.
- Auxiliary space: `O(n)` for the copy and mapping; `O(u)` for the distinct-value table alone.

You can use a hash map from value to rank after sorting `unique` for `O(1)` average-case lookups, while accounting for overhead and hashing assumptions. If there are only a few elements, compression can cost more than it saves.

### 5.2. Ranks are not original values

If the problem needs to **return coordinates** to the caller, retain `unique` to decode: `originalValue = unique[rank]`. Discarding this table makes recovering original values from ranks impossible.

If updates introduce **new values absent from `unique`**, old ranks cannot serve the new values directly. Rebuild the compression, use a dynamic structure, or collect all possible values upfront for offline processing.

## 6. Compressing Interval Endpoints: Avoiding Point-by-Point Iteration

Another problem: given many intervals on an integer line, compute:

- How many **integer points** belong to at least one interval?
- What is the maximum number of intervals covering a single point?
- What is the total coverage multiplicity if a point is counted once per covering interval?

Example with three **closed integer intervals**:

```text
[2,5], [4,8], [10,10]
```

Covered integer points are `2,3,4,5,6,7,8,10`, totaling **8 distinct points**. The first two intervals both cover `4` and `5`, so maximum overlap is **2**. Counting multiplicity gives `4+5+1=10`.

### 6.1. Converting to half-open intervals on integers

Convert closed interval bounds:

```text
[2,5]   -> [2,6)
[4,8]   -> [4,9)
[10,10] -> [10,11)
```

Landmarks where coverage can change are:

```text
[2, 4, 6, 9, 10, 11]
```

This is a sorted, deduplicated list of **actual coordinates**, not pure ranks. Between any two consecutive landmarks, no interval starts or ends, so coverage remains constant.

### 6.2. Using a difference array over compressed landmarks

Let `xs` be the strictly increasing array of landmarks. For each interval `[L,R)`:

- Find `i=lowerBound(xs,L)`.
- Find `j=lowerBound(xs,R)`.
- Record `change[i]+=1`, `change[j]-=1`.

When sweeping from `xs[t]` to `xs[t+1]`, the cumulative sum of changes gives the **number of intervals covering** the entire half-open segment `[xs[t], xs[t+1])`.

| Segment between landmarks | Count of integer points | Covering intervals | Contribution to multiplicity |
| --- | ---: | ---: | ---: |
| `[2,4)` | 2 | 1 | 2 |
| `[4,6)` | 2 | 2 | 4 |
| `[6,9)` | 3 | 1 | 3 |
| `[9,10)` | 1 | 0 | 0 |
| `[10,11)` | 1 | 1 | 1 |

Hence:

\[
\text{Covered integer points} =2+2+3+1=8,
\]

\[
\text{Total multiplicity} =2+4+3+0+1=10,
\]

\[
\text{Maximum overlap}=2.
\]

**Sweep invariant:** after adding all events at `xs[t]`, `active` equals the number of intervals covering the integer points in `[xs[t],xs[t+1])`. Since no boundaries fall inside that segment, `active` stays constant until the next landmark.

### 6.3. Why retain the true length between two landmarks?

A serious error is treating consecutive landmarks in `xs` as "one unit apart." Actually `xs[2]=6` and `xs[3]=9` are **3** apart. `[6,9)` contains integer points `6,7,8`, not one point.

Therefore:

- **Rank/index** locates positions inside the compressed structure.
- **Original coordinate values** compute length `xs[t+1]-xs[t]`.
- Compute coverage by summing `active×true length`.

Coordinate compression shrinks the number of positions processed **without changing the metric** of the original axis.

### 6.4. Cost

With `q` intervals:

1. Generate `2q` start/end landmarks: `O(q)`.
2. Sort and deduplicate landmarks: `O(q log q)`.
3. Map both endpoints of each interval via binary search: `O(q log q)`.
4. Update difference array and sweep segments: `O(q)`.

Total time is `O(q log q)`, space is `O(q)`, **independent of the arithmetic width of the coordinate domain**. Compared to scanning billions of integer points directly, the savings are huge when the number of intervals is small.

If a problem requires printing **coverage values at every single point across a huge domain**, billions of values cannot be printed in `O(q log q)` time; compression helps represent results **by constant-coverage segments** or serve selective queries.

## 7. Length, Point Count, and Boundary Handling Are Different Things

Distinguish three problem types accurately:

1. **Discrete integer points:** closed `[2,5]` contains `4` integer points `2,3,4,5`. Converting to `[2,6)` and subtracting endpoints gives `4` validly.
2. **Continuous length on the real line:** `[2,5]` has length `3`, not `4`. Open/closed endpoints do not alter Lebesgue length, though they can affect point intersection.
3. **Counting concurrent intervals at a boundary point:** `[1,3)` and `[3,5)` do not both cover `x=3`; closed `[1,3]` and `[3,5]` both contain `3`.

Consequently, the same coordinates may require **different event tie-breaking rules** when two events share a coordinate. When sweeping half-open `[L,R)` and querying state at a landmark, intervals ending at `R` must be excluded from coverage at `R`; for closed intervals counting boundary overlaps, handle events according to the matching policy.

The Java code in Section 10 counts **covered integer points** by converting closed integer intervals to half-open `[L,R+1)`, avoiding this ambiguity. Never reuse that formula for continuous length of a closed interval over real numbers.

## 8. Sorting and Normalizing Intervals When Merging Is Needed

Another common interval transformation is **merging overlapping intervals** to reduce the number of intervals to process.

Example with half-open intervals:

```text
[1,4), [2,6), [8,10), [9,12)
```

After sorting by left endpoint and merging intersecting intervals:

```text
[1,6), [8,12)
```

Algorithm pattern:

1. Verify `L≤R` for each interval and standardize the convention.
2. Sort intervals by `L` ascending, then `R` ascending for deterministic output.
3. Maintain a current interval `[start,end)`.
4. If the next interval satisfies `L<end`, the two intervals **overlap with positive length**; set `end=max(end,R)`.
5. Otherwise, emit the current interval and start a new one.

**Touching-endpoint policy must be defined explicitly.** `[1,3)` and `[3,5)` do not intersect under half-open rules; however, if the problem wants to represent **a gapless union** with minimal intervals, they can merge into `[1,5)` when `L≤end`. Neither `<` nor `<=` is universally right; match "overlapping" vs. "touching also merges."

Typical complexity is `O(q log q)` to sort and `O(q)` to sweep; extra memory depends on sorting and output storage.

Never confuse **merging intervals** with **counting coverage**: once merged, you know the union of intervals, yet you have lost how many original intervals overlapped at each point. If maximum overlap is needed, keep events or an appropriate structure rather than only merged intervals.

## 9. Input Structure Transformation: Edge List to Adjacency List

Not all preprocessing deals with numbers or intervals. Sometimes **the data storage layout** dictates whether an algorithm runs fast or slow.

Given a directed graph with `V` vertices numbered `0..V-1` and `E` edges. Input is commonly an **edge list**:

```text
V = 4
Edges:
0 -> 1
0 -> 2
2 -> 3
1 -> 3
```

Keeping only an edge list forces scanning all `E` edges just to find outgoing neighbors of vertex `0`. In BFS/DFS, neighbor lookups occur repeatedly, so converting to an **adjacency list** helps:

```text
adj[0] = [1,2]
adj[1] = [3]
adj[2] = [3]
adj[3] = []
```

Conversion steps:

1. Allocate `V` empty lists.
2. For each directed edge `(u,v)`, validate `0≤u,v<V`.
3. Append `v` to `adj[u]`.

Building the adjacency list takes `O(V+E)` time and `O(V+E)` space to store vertices and edges. Standard BFS/DFS on adjacency lists also runs in `O(V+E)` because each vertex and edge is inspected a bounded number of times.

### 9.1. Preserving graph semantics

- **Directed graph:** `u→v` adds `v` only to `adj[u]`.
- **Undirected graph:** each edge is typically stored **bidirectionally**: add `v` to `adj[u]` and `u` to `adj[v]`. Handle self-loops `u=v` per the problem's storage convention.
- **Parallel edges:** if input lists `(u,v)` twice, simple code stores both; if a simple graph without parallel edges is required, deduplicate explicitly.
- **Edge weights:** store `(target, weight)` pairs; never drop weights during conversion.
- **1-based vertices:** normalize to 0-based **once** if internal arrays are 0-based.
- **Neighbor order:** appending in input order does not sort adjacency lists. If neighbor traversal order matters, sort each list or enforce a specific policy.

### 9.2. Edge list, adjacency list, and adjacency matrix

| Structure | Typical space | Iterate neighbors of `u` | Check specific edge `u→v` |
| --- | --- | --- | --- |
| Edge list | `O(E)`, excluding vertex list | May scan `O(E)` | May take `O(E)` |
| Adjacency list | `O(V+E)` | `O(outdegree(u))` to scan all | `O(outdegree(u))` if list is unindexed |
| Adjacency matrix | `O(V²)` | Scan one row `O(V)` | `O(1)` |

Sparse graphs (`E` small relative to `V²`) fit adjacency lists well. Very dense graphs or workloads querying edge existence repeatedly may favor an adjacency matrix. If running BFS over an edge list forces scanning every edge at each vertex, converting to an adjacency list dramatically reduces total time.

**This is a textbook example of input structure transformation:** the data represents the exact same graph, yet post-preprocessing operation costs change fundamentally.

## 10. Java 17+ — Standalone Runnable Example

The file **`RangeDomainInputDemo.java`** demonstrates four transformations in one program:

1. Prefix sums and range query `[L,R)`.
2. Difference array for additive updates over closed integer ranges.
3. Value compression and endpoint compression to compute covered integer points.
4. Converting a **directed edge list** into an adjacency list.

The program uses `long` for sums, `right+1` endpoints, and segment widths; it never mutates input arrays.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RangeDomainInputDemo {

    static long[] prefixSums(int[] input) {
        Objects.requireNonNull(input, "input");

        long[] prefix = new long[input.length + 1];
        for (int i = 0; i < input.length; i++) {
            prefix[i + 1] = prefix[i] + input[i];
        }
        return prefix;
    }

    // Queries a half-open interval [left, rightExclusive).
    static long rangeSum(
            long[] prefix, int left, int rightExclusive) {

        Objects.requireNonNull(prefix, "prefix");
        if (left < 0 || rightExclusive < left
                || rightExclusive >= prefix.length) {
            throw new IllegalArgumentException("invalid range");
        }

        return prefix[rightExclusive] - prefix[left];
    }

    // Each update is {left, rightInclusive, delta}.
    static long[] applyRangeAdds(int[] input, int[][] updates) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(updates, "updates");

        long[] change = new long[input.length + 1];

        for (int[] update : updates) {
            if (update == null || update.length != 3) {
                throw new IllegalArgumentException("invalid update");
            }

            int left = update[0];
            int right = update[1];
            int delta = update[2];

            if (left < 0 || left > right
                    || right >= input.length) {
                throw new IllegalArgumentException("invalid range");
            }

            change[left] += delta;
            change[right + 1] -= delta;
        }

        long[] result = new long[input.length];
        long active = 0;

        for (int i = 0; i < input.length; i++) {
            active += change[i];
            result[i] = (long) input[i] + active;
        }

        return result;
    }

    // Equal original values map to the same rank.
    static int[] compressValues(int[] input) {
        Objects.requireNonNull(input, "input");

        int[] unique = input.clone();
        Arrays.sort(unique);

        int count = 0;
        for (int i = 0; i < unique.length; i++) {
            if (count == 0 || unique[count - 1] != unique[i]) {
                unique[count++] = unique[i];
            }
        }

        int[] dictionary = Arrays.copyOf(unique, count);
        int[] ranks = new int[input.length];

        for (int i = 0; i < input.length; i++) {
            ranks[i] = Arrays.binarySearch(dictionary, input[i]);
        }
        return ranks;
    }

    // These intervals are CLOSED over integer points: [left, right].
    record CoverageSummary(
            long[] endpoints,
            long coveredPoints,
            long multiplicityPoints,
            long maxOverlap) {
    }

    static CoverageSummary summarizeIntegerRanges(int[][] ranges) {
        Objects.requireNonNull(ranges, "ranges");

        if (ranges.length == 0) {
            return new CoverageSummary(new long[0], 0, 0, 0);
        }
        if (ranges.length > Integer.MAX_VALUE / 2) {
            throw new IllegalArgumentException("too many ranges");
        }

        long[] endpoints = new long[2 * ranges.length];

        for (int i = 0; i < ranges.length; i++) {
            int[] range = ranges[i];

            if (range == null || range.length != 2
                    || range[0] > range[1]) {
                throw new IllegalArgumentException("invalid interval");
            }

            endpoints[2 * i] = (long) range[0];
            endpoints[2 * i + 1] = (long) range[1] + 1L;
        }

        Arrays.sort(endpoints);

        int count = 0;
        for (int i = 0; i < endpoints.length; i++) {
            if (count == 0
                    || endpoints[count - 1] != endpoints[i]) {
                endpoints[count++] = endpoints[i];
            }
        }

        long[] xs = Arrays.copyOf(endpoints, count);
        long[] diff = new long[xs.length];

        for (int[] range : ranges) {
            int begin = Arrays.binarySearch(xs, (long) range[0]);
            int end = Arrays.binarySearch(
                    xs, (long) range[1] + 1L);

            diff[begin]++;
            diff[end]--;
        }

        long active = 0;
        long covered = 0;
        long multiplicity = 0;
        long maxOverlap = 0;

        for (int i = 0; i + 1 < xs.length; i++) {
            active += diff[i];
            long width = xs[i + 1] - xs[i];

            if (active > 0) {
                covered += width;
            }

            multiplicity += active * width;
            maxOverlap = Math.max(maxOverlap, active);
        }

        return new CoverageSummary(
                xs, covered, multiplicity, maxOverlap);
    }

    // Directed edge list -> adjacency list.
    static List<List<Integer>> directedAdjacency(
            int vertexCount, int[][] edges) {

        if (vertexCount < 0) {
            throw new IllegalArgumentException("negative vertex count");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> adj = new ArrayList<>(vertexCount);
        for (int v = 0; v < vertexCount; v++) {
            adj.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("invalid edge");
            }

            int from = edge[0];
            int to = edge[1];

            if (from < 0 || from >= vertexCount
                    || to < 0 || to >= vertexCount) {
                throw new IllegalArgumentException("vertex out of range");
            }

            adj.get(from).add(to);
        }

        return adj;
    }

    public static void main(String[] args) {
        int[] a = {3, 1, 4, 1, 5};
        long[] prefix = prefixSums(a);

        System.out.println("Prefix: " + Arrays.toString(prefix));
        System.out.println("Sum [1,4): " + rangeSum(prefix, 1, 4));

        int[][] updates = {{1, 3, 2}, {0, 0, -1}};
        System.out.println("After updates: "
                + Arrays.toString(applyRangeAdds(a, updates)));

        int[] sparse = {1_000_000_000, -5, 1_000_000_000, 7};
        System.out.println("Ranks: "
                + Arrays.toString(compressValues(sparse)));

        int[][] integerRanges = {{2, 5}, {4, 8}, {10, 10}};
        CoverageSummary summary =
                summarizeIntegerRanges(integerRanges);

        System.out.println("Compressed endpoints: "
                + Arrays.toString(summary.endpoints()));
        System.out.println("Covered integer points: "
                + summary.coveredPoints());
        System.out.println("Total multiplicity: "
                + summary.multiplicityPoints());
        System.out.println("Maximum overlap: "
                + summary.maxOverlap());

        int[][] directedEdges = {
                {0, 1}, {0, 2}, {2, 3}, {1, 3}
        };

        System.out.println("Adjacency: "
                + directedAdjacency(4, directedEdges));
        System.out.println("Original: " + Arrays.toString(a));
    }
}
```

Compile and run with **JDK 17 or higher** from the directory containing the file:

```bash
javac RangeDomainInputDemo.java
java RangeDomainInputDemo
```

Exact output:

```text
Prefix: [0, 3, 4, 8, 9, 14]
Sum [1,4): 6
After updates: [2, 3, 6, 3, 5]
Ranks: [2, 0, 2, 1]
Compressed endpoints: [2, 4, 6, 9, 10, 11]
Covered integer points: 8
Total multiplicity: 10
Maximum overlap: 2
Adjacency: [[1, 2], [3], [3], []]
Original: [3, 1, 4, 1, 5]
```

### 10.1. Key Points in the Program

- `prefixSums` builds an array of length `n+1`, so `prefix[0]=0` covers the empty prefix and `prefix[n]` holds the total sum.
- `rangeSum` takes an **exclusive right bound**; `rightExclusive` may equal `n` but not exceed `n`.
- `applyRangeAdds` instead takes **closed `[left,rightInclusive]`** updates; hence it updates `change[right+1]-=delta`. Variable names and comments clearly distinguish the two conventions.
- `change` and the output are `long[]` to prevent `int` overflow under repeated additions. The program still assumes mathematical sums stay within `long`.
- `compressValues` sorts a **clone**, deduplicates, and uses binary search. Negative or huge integers are compressed without directly indexing an array by raw values.
- `summarizeIntegerRanges` casts closed right endpoints to `long` **before adding 1**. Thus an interval ending at `Integer.MAX_VALUE` will not overflow `int` during normalization.
- Both endpoints of each interval are looked up in the **sorted original landmark array**, while each segment's width remains `xs[i+1]-xs[i]`, not `1`.
- `directedAdjacency` adds only edges from `from` to `to`. For undirected graphs, add reverse edges; the current code retains parallel edges and self-loops if present in input.
- Array `a` remains untouched across operations; the final line prints it to verify the contract.
- The program uses Java 17's `record CoverageSummary`. The example needs no frameworks or libraries outside the JDK.

### 10.2. Per-Method Costs

| Method | Time | Auxiliary space |
| --- | --- | --- |
| `prefixSums` | `O(n)` | `O(n)` |
| `rangeSum` after prefix | `O(1)` | `O(1)` |
| `applyRangeAdds` with `q` updates | `O(n+q)` | `O(n)` |
| `compressValues` | `O(n log(n+1))` | `O(n)` |
| `summarizeIntegerRanges` with `q` ranges | `O(q log(q+1))` | `O(q)` |
| `directedAdjacency` with `V` vertices and `E` edges | `O(V+E)` | `O(V+E)` |

Bounds assume constant-time array/index access and integer arithmetic, excluding output printing. For Java graphs using objects, list allocation overhead also matters on resource-constrained systems.

## 11. Distinguishing Equivalent vs. Lossy Transformations

**A good transformation need not preserve every input detail.** What is mandatory is preserving the exact information the problem needs.

| Transformation | Preserved | May be lost or altered |
| --- | --- | --- |
| `[L,R]` → `[L,R+1)` on integer indices | Exact set of integer points | Boundary notation; does not apply identically to reals |
| Prefix sums | Recover cell values via prefix differences without overflow | Instant point updates are no longer cheap |
| Difference array | Cumulative effect of range updates | Individual cell values are unavailable until the scan |
| Value compression to ranks with `unique` | Order, equality comparisons, decodability | Arithmetic distances are absent from ranks |
| Landmark compression for interval sweeps | State transition points and true widths when `xs` is kept | Keeping only ranks loses true lengths |
| Merging intervals | Union of intervals | Coverage counts and original interval identities |
| Edge list → adjacency list | Directed edge structure when converted properly, including multiplicities | Global edge listing order changes when grouped by vertex |

This leads to a design rule:

> Before preprocessing, state clearly **what output must be preserved**. If a later step needs information that was discarded, the current transformation is unsuitable.

For instance, if only equality and relative comparison are needed, ranks suffice; if distances between values are needed, keep original values. If only total union length is needed, merging intervals can suffice; if peak overlap is needed, merging upfront destroys the overlap counts.

## 12. Offline Preprocessing vs. Online Processing

One factor directly affecting transformation choice is **whether all data and queries are known upfront**.

### Offline

All updates, intervals, or values that can appear are known before computing answers. You can then:

- Collect all landmarks and run coordinate compression.
- Sort all events by position.
- Record all updates into a difference array, then scan once to materialize results.
- Convert edge lists into adjacency lists before running BFS.

Preprocessing cost amortizes across all subsequent operations. For example, prefix sums reduce `q` range-sum queries on a static array to `O(n+q)`.

### Online

Queries arrive continuously and may demand immediate answers; future data is unknown. In this setting:

- Difference arrays that record updates for a final scan **cannot** answer current values after every update.
- Static coordinate compression may need rebuilding when new values arrive.
- Prefix sum arrays may need recomputing on element changes.
- Fenwick trees, segment trees, ordered maps, dynamic structures, or incremental update strategies may be needed.

Never label an offline algorithm "faster" when the system must serve online queries. **When answers are required** is part of the specification.

## 13. Common Mistakes When Transforming Intervals, Domains, and Structures

1. **Mixing up closed and half-open intervals.** Using `R-L` on `[L,R]` misses one element.
2. **Mixing up 1-based and 0-based.** Subtracting `1` from both endpoints of a closed 1-based query and using half-open shifts the right endpoint off.
3. **Overflow when computing `R+1`.** Casting after adding is too late if `int` addition already overflowed.
4. **Applying `+1` to continuous real intervals.** That conversion only preserves point sets on discrete integers.
5. **Using prefixes on mutated data without updating prefixes.** Queries return stale results.
6. **Updating a difference array but forgetting the cumulative scan.** The difference array holds boundary events, not final cell values.
7. **Using offline difference arrays for online queries.** Before scanning, per-index state is incomplete.
8. **Indexing arrays directly with huge keys.** Causes out-of-memory or negative-index errors.
9. **Compressing to ranks and subtracting ranks for lengths.** Loses true distances between original values.
10. **Omitting boundaries from the compressed coordinate list.** Intervals cannot map properly if a start/end landmark was missed.
11. **Sorting data without preserving metadata.** If records carry `id`s or weights, carry them alongside keys.
12. **Merging intervals and still expecting to compute coverage counts.** Merging erases how many intervals overlapped.
13. **Mishandling equal-coordinate events.** Closed and half-open intervals interpret boundaries differently.
14. **Converting an undirected graph as if it were directed.** Adding only one direction drops half the adjacency edges.
15. **Converting 1-based vertex labels to 0-based multiple times.** Produces wrong or negative indices.
16. **Assuming adjacency lists always beat adjacency matrices.** Depends on graph density and query mix.
17. **Ignoring preprocessing cost.** `O(n log n)` value compression may not pay off for a single linear scan.
18. **Lacking an invalid-input contract.** Reversed interval bounds, out-of-range coordinates, or edges to nonexistent vertices must be handled intentionally.

## 14. Transformation Design Checklist

Before writing code:

1. **What output is genuinely needed?** Range sums, coverage, multiplicities, neighbor lists, or value ranks?
2. **Indices and bounds:** 0-based or 1-based, closed or half-open, are empty ranges valid?
3. **Data domain:** integers or reals, negatives, extreme values, duplicate keys, or unseen future elements?
4. **Which transformation preserves the required information?** Must we keep a reverse map, original values, or record identities?
5. **What operations follow?** Many queries, many updates, online queries, event sweeps, or BFS?
6. **Numeric types:** is `int` sufficient; could products, `right+1`, total length, or total multiplicity overflow?
7. **Preprocessing cost:** will subsequent queries offset initial time and memory?
8. **Invariant:** after normalizing, compressing, or converting, what remains true and sufficient to prove correctness?
9. **Edge cases:** empty input, all duplicates, shared endpoints, single-point intervals, min/max values, zero-edge graphs, isolated vertices.
10. **Differential testing:** on small inputs, can a simpler obviously-correct algorithm verify the output?

## 15. Self-Check Exercises

**Exercise 1 — Interval conventions.** Given `a=[3,1,4,1,5]`, convert the **1-based closed query `[2,4]`** to 0-based half-open form. Compute the range sum with prefix sums.

**Exercise 2 — Difference array.** Given `a=[3,1,4,1,5]`, apply two closed updates: add `2` to `[1,3]` and subtract `1` from `[0,0]`. Write the `diff` events and compute the final array.

**Exercise 3 — Value compression.** Given `[1_000_000_000,-5,1_000_000_000,7]`, find `unique` and the rank array. Why can't `rank(7)-rank(-5)` substitute for the arithmetic distance between `7` and `-5`?

**Exercise 4 — Endpoint compression.** Given closed integer intervals `[2,5],[4,8],[10,10]`, list the normalized half-open landmarks, covered integer point count, total multiplicity, and maximum overlap.

**Exercise 5 — Extreme domain bounds.** In Java, why is `(long)right+1L` safer than `(long)(right+1)` when `right=Integer.MAX_VALUE`? Can a similar formula extend when `right=Long.MAX_VALUE` without using a wider numeric type?

**Exercise 6 — Graph structure.** What is the adjacency list for a directed graph with 4 vertices `0..3` and four edges `0→1,0→2,2→3,1→3`? If the problem changes to an undirected graph, how must the conversion change?

**Exercise 7 — Information loss.** If only compressed ranks are kept and `unique` is discarded, can original input values be recovered? If intervals are merged into their union, can maximum overlap still be determined?

**Exercise 8 — Online vs. offline.** Given `q` range-add updates on an array of length `n`, where only the final array is queried after all updates, which approach fits? If range sums must be queried immediately after every update, does that choice still guarantee fast queries?

### Suggested Answers

1. Convert to `[1,4)`. With `prefix=[0,3,4,8,9,14]`, the sum is `prefix[4]-prefix[1]=9-3=6`.
2. `diff=[-1,3,0,0,-2,0]`. Scanning produces deltas `[-1,2,2,2,0]` and final result `[2,3,6,3,5]`.
3. `unique=[-5,7,1_000_000_000]`; ranks `[2,0,2,1]`. Ranks preserve order only, not distance; `7-(-5)=12` whereas the rank difference is `1`.
4. Landmarks `[2,4,6,9,10,11]`; covered integer points **8**; total multiplicity **10**; maximum overlap **2**.
5. Adding in `int` overflows `right+1` before widening. Casting to `long` first avoids `int` overflow. If `right=Long.MAX_VALUE`, `long` itself cannot represent the next integer; a different boundary convention or wider type is required.
6. Directed adjacency list: `[[1,2],[3],[3],[]]`. For an undirected graph, add the reverse edge for each edge per storage convention.
7. No; the reverse map `unique` is required to decode original values. Merging intervals keeps only the union and generally discards overlap counts.
8. Use a **difference array** for `q` updates followed by one scan: `O(n+q)`. If queries must be answered after each update, an online mechanism such as a Fenwick tree or segment tree is needed depending on update and query types.

## Key Takeaways

**Interval transformations** standardize indexing conventions and allow accurate boundary usage in prefix/difference arrays. **Value domain transformations** map sparse data to compact indices via coordinate compression, while retaining original coordinates whenever lengths are needed. **Input structure transformations** such as edge list to adjacency list align data layout with upcoming access patterns. Preprocessing pays off when it **preserves sufficient information for outputs**, maintains a sound invariant, handles boundaries safely, and saves cost across the entire sequence of operations/queries rather than merely making data look tidier.