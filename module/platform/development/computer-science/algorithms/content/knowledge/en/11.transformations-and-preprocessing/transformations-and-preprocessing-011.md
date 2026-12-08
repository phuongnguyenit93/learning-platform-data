# Evaluating When Preprocessing Cost Is Not Worth the Query Count

Many algorithms trade **upfront preparation time** for **faster queries**: computing prefix sum arrays for range sums, sorting for binary search, building hash tables for lookups, creating sparse tables for range minimum queries, or indexing large datasets. These techniques excel when serving **many queries over rarely changing data**. However, when there are only a few queries, each query inspects very few elements, data mutates frequently, or memory is tight, building auxiliary structures can cost far more than solving directly.

This lesson belongs to **Transformations and Preprocessing**. The goal is not memorizing "`O(1)` prefix sum per query" but knowing how to answer the more important question:

> **Across the data lifecycle and actual query count, will the upfront preprocessing investment pay for itself?**

We will model total cost, find break-even thresholds, compare approaches, analyze update impacts, build a Java 17+ strategy planner, and verify results independently.

## 1. Separating Structure Build Cost from Query Cost

Suppose the original dataset has size `n` and must answer `q` queries. There are two approaches:

- **Direct processing (on-demand):** each query reads the original data and computes the answer immediately, without building a global index.
- **Preprocessing:** pay an upfront cost to build an auxiliary structure, then answer each query with less work.

Let:

- `D(n)`: average cost of one direct query under **the query distribution under consideration**.
- `P(n)`: cost to build the preprocessed structure.
- `F(n)`: cost of one query against the built structure.
- `M(n)`: auxiliary memory needed to retain the preprocessed structure.
- `q`: number of queries **that will actually run against the same data version**.

In a simple model where data does not mutate and all queries have uniform cost:

```text
T_direct(q) = q * D(n)
T_pre(q)    = P(n) + q * F(n)
```

Preprocessing wins on total work when:

```text
P(n) + q*F(n) < q*D(n)

=> q*(D(n) - F(n)) > P(n)

=> q > P(n) / (D(n) - F(n))   if D(n) > F(n)
```

If `D(n)≤F(n)`, this model **has no positive query threshold** capable of paying back `P(n)>0`. If `D(n)>F(n)`, the break-even point is where direct cost equals preprocessing + query cost; `q` must **exceed** that point for real savings. When two strategies tie on estimated cost, prefer the one with lower memory/complexity unless other constraints dictate otherwise.

**Remember:** `O(1)` per query does not mean **the whole program is `O(1)`**. Building an `O(n)` prefix sum to answer a single `O(1)` query still costs `O(n)` overall, whereas scanning three elements takes just three steps.

### When query costs are not uniform

For query `i` with direct cost `D_i`, the more accurate formula is:

```text
T_direct = sum(D_i), i=1..q
T_pre    = P + sum(F_i), i=1..q
```

Hence **query count alone is insufficient**. Ten queries over ranges of length 1–2 can be cheaper than one full-dataset scan; ten queries over long ranges can flip the conclusion.

These expressions are **cost models**, not nanosecond-accurate runtime predictions. Allocations, caching, locality, bounds checks, GC, JIT, comparison/hash cost, data warm-up, and input distribution all shift constant factors. Use Big-O to rule out clearly unsuitable approaches, then benchmark on realistic workloads when performance matters.

## 2. Foundational Example: Direct Range Sum vs. Prefix Sum Array?

Given an array possibly containing negative numbers, return the sum of the **inclusive** range `[l,r]` with `0≤l≤r<n`.

### Approach A — compute directly for each query

```java
static long directSum(int[] a, int left, int right) {
    long total = 0;
    for (int i = left; i <= right; i++) {
        total += a[i];
    }
    return total;
}
```

This is an **illustrative method snippet**, not a standalone Java program. A query of length `L=r−l+1` performs `L` additions/reads, so:

- Time per query: `Θ(L)`, **not necessarily `Θ(n)`**.
- Auxiliary memory: `O(1)`.
- Zero setup; if a value changes at one position, the next scan automatically reads the updated value.

### Approach B — build prefix sums once

Set `prefix[0]=0` and:

```text
prefix[i+1] = prefix[i] + a[i]       (0 <= i < n)
sum(l,r)    = prefix[r+1] - prefix[l]
```

Example:

```text
a      = [ 3, -1, 4, 1, 5, -9, 2, 6 ]
prefix = [ 0,  3, 2, 6, 7, 12, 3, 5, 11 ]
```

The sum of `[2,5]` is `prefix[6]−prefix[2]=3−2=1`, matching `4+1+5−9=1`.

- Building prefix sums: `Θ(n)` time, `long[n+1]` uses `Θ(n)` memory.
- Each range-sum query: `Θ(1)` time, two prefix reads and one subtraction.
- For `q` queries: `Θ(n+q)` instead of `Θ(∑L_i)` for the direct approach.

Use `long` for prefixes and sums to avoid `int` overflow when adding many integers; using `long` is part of the data contract and does not make overflow disappear automatically for wider input types.

### When are prefix sums "not worth it"?

Consider an illustrative model **counting equivalent access/compute units**:

- Direct scan: roughly `L` units for a segment of length `L`.
- Build prefix: roughly `n` units.
- Each prefix query: roughly `2` units for two prefix reads, ignoring minor overhead.

When segments have average length `L>2`:

```text
q * L > n + 2*q
=> q > n / (L - 2)
```

For example, with `n=100,000` and average length `L=10`: it takes **more than 12,500 queries** to pay off under this unit model. With only `50` queries, scanning `10` elements each time (roughly `500` elements total) is far less work than building a prefix array over `100,000` elements.

If `L=500`, the threshold is `q>100,000/498≈200.8`, i.e., **201 queries** under the model. A program running around `1,000` such queries has good reason to use prefix sums, provided data is static and memory allows.

**Do not interpret 12,500 or 201 as actual machine benchmarks:** the formula intentionally assigns simple weights to illustrate the decision. On real hardware, additions, memory reads, array allocations, branches, and CPU caches do **not** have uniform costs. What matters is **factoring in `n`, query length, and query count**, not just the `O(1)` label.

### When each range has a different length

No average is needed if all queries are known upfront:

```text
directUnits = sum(right_i - left_i + 1)
prefixUnits = n + 2*q

Choose PREFIX in the model when directUnits > prefixUnits.
```

With `a=[3,-1,4,1,5,-9,2,6]`:

| Query batch | Count `q` | Total direct scan length | `n+2q` | Strategy with fewer units |
| --- | ---: | ---: | ---: | --- |
| `[0,0]`, `[3,4]`, `[5,7]` | 3 | `1+2+3=6` | `8+6=14` | **Direct scan** |
| `[2,5]` repeated 10 times | 10 | `10×4=40` | `8+20=28` | **Prefix** between the two compared |
| No queries | 0 | `0` | `8` | **No preprocessing** |

The case where `[2,5]` repeats identically also has a **third option**: compute once and **cache that exact answer**, then reuse it while the input is unchanged. When identical queries repeat heavily, caching by query key can beat both repeated scanning and full-array prefixing. The table above intentionally compares **two strategies** to teach break-even calculation.

## 3. Why Can Preprocessing Be Wasteful Despite Fast Queries?

There are four distinct sources of waste:

1. **Low query count:** the structure build cost is never amortized. Asking once for the minimum of 20 elements does not justify building a sparse table for a million-element array.
2. **Already cheap queries:** if queried segments are very short, or target values typically appear early in linear scans, the savings `D−F` are tiny.
3. **Frequently changing data:** preprocessed data can go **stale**; updating indices, rebuilding, or synchronizing snapshots introduces new cost.
4. **High memory and constant factors:** arrays, hash tables, objects, pointers, GC, and cache misses can make real performance worse than Big-O suggests in some scenarios.

Beyond total runtime, application requirements may include **fast first-query response**, short startup, low memory footprint, or strict freshness guarantees. An index with great post-build throughput may fail **cold-start latency** targets.

### When queries can terminate early

Suppose the question is "does value `x` exist in an unsorted array?" and `x` may appear near index `0`. Linear search has **best-case `O(1)`**, worst-case `O(n)`. Building a hash set still reads the entire array in expected `O(n)`. Avoid assuming average cost `n` for every query when real workloads frequently stop early.

The same holds for feasibility checks: if inspecting the first few elements suffices to return `false`, building a full index before such a query can cost more than checking directly.

## 4. Comparing Familiar Preprocessing Types

| Problem | Without preprocessing | Preprocessing & queries | When easily **not worth it** |
| --- | --- | --- | --- |
| Range sum `[l,r]` on static array | Scan `O(L)` | Prefix build `O(n)`, query `O(1)`, space `O(n)` | Few queries or very short ranges |
| Search value in unsorted array | Scan `O(n)` worst-case, can stop early | `HashSet`: expected `O(n)` build, `O(1)` query, space `O(n)` | Few lookups; tight RAM; need frequencies rather than presence |
| Search many keys in unsorted array | Scan `O(n)`/key | Copy & sort `O(n log n)`, binary search `O(log n)`/key | Few keys, must preserve original order/indices with no sort budget |
| Static range min/max | Scan `O(L)` | Sparse table build `O(n log n)`, space `O(n log n)`, min query `O(1)` | Few queries or frequent value updates |
| Point-updated range min/sum | Scan `O(L)`, array update `O(1)` | Segment tree build `O(n)`, query & update `O(log n)`, space `O(n)` | Few queries and updates, or only tiny ranges |
| Rectangle sum on static matrix | Scan `O(rect area)` | 2D prefix build `O(RC)`, query `O(1)`, space `O(RC)` | Only a few small rectangles, huge matrix |
| "How many times does `x` appear?" | Linear count `O(n)` | `HashMap<value,count>` expected `O(n)` build; `O(1)` query | Only a few values; map allocation too costly |
| Many graph path queries | Run path search per source/query | Preprocess structure suited to graph type, weights, and query count | Only a few sources; huge index memory; graph changes constantly |

**Do not confuse "existence" with "occurrence count."** `HashSet` deduplicates and tracks presence only; counting requires a frequency map or matching structure. Likewise, binary search after sorting can count duplicate groups via lower/upper bound, yet must include the sort cost, and direct sorting destroys **original indices**.

**Sparse tables** for `min` overlap two blocks of length `2^k` safely because `min(x,x)=x` (idempotence); never copy that `O(1)` overlapping-block formula directly to **addition**, as overlaps get double-counted.

**Segment trees** suit updates well, yet for a single range sum of length 5, building an `O(n)` tree just to turn 5 steps into `O(log n)` is unnecessary.

## 5. Accounting for Updates: Preprocessing Costs May Be Paid Repeatedly

The `P+qF` model assumes **static data** or zero-cost index updates. With `u` updates, include maintenance costs:

```text
T_direct = sum(queryDirectCost_i) + sum(updateDirectCost_j)

T_index  = P_initial
         + sum(queryIndexedCost_i)
         + sum(indexMaintenanceCost_j)
         + rebuilds when incremental updates are unsupported
```

Example with prefix sums under `a[pos] += delta`:

- Original array: updating one element takes `O(1)`.
- Static prefix: every `prefix[i]` with `i>pos` must add `delta`, or the array must be rebuilt. That update can take **`Θ(n)`** worst-case.
- Answering queries with the **stale** prefix without updating yields **wrong** results.

Concrete example:

```text
initial a       = [3,-1,4,1,5,-9,2,6]
sum(2,4)        = 4+1+5 = 10

update a[3] from 1 to 11
new sum(2,4)    = 4+11+5 = 20

old prefix      still returns 10 -> wrong for current data
```

When point updates and range-sum queries occur frequently, consider a **Fenwick tree (Binary Indexed Tree)**: `O(n)` linear-time build (or `O(n log n)` via sequential inserts), `O(log n)` update, `O(log n)` prefix sum, and `O(log n)` range sum from two prefix sums. Segment trees share a similar trade-off across broader range merges.

**Yet Fenwick/segment trees are not automatically worthwhile either.** With only a handful of queries and updates, direct scanning plus array writes can do less work than building and maintaining a tree.

### "Staticness" must be measured over data lifetimes

The same array may serve:

- A function taking 3 queries and exiting;
- A service handling 10,000 queries before data mutates;
- An application mutating the array after every query;
- Concurrent sessions each holding a separate snapshot.

These four cases have **different break-even points**. If data changes so frequently that an index is rebuilt repeatedly, do not sum all queries across a month into a single `q` while ignoring rebuilds. **Count `q` per valid lifetime of the index**, or include index-maintenance costs across updates.

For query caches, keys must carry the **data version** or use a sound invalidation mechanism. Caching by `(l,r)` without invalidating on data edits returns stale results even when the addition formula itself is spotless.

## 6. Known Queries Upfront (Offline) vs. Arriving Incrementally (Online)

**Offline:** all queries—or at least length and count statistics—are known beforehand. We can:

- Compute `∑L_i` accurately and compare against prefix build cost.
- Detect duplicate queries to cache results.
- Group queries by region, order, or structure; sometimes a specialized offline algorithm beats even a global index.
- Decide once before execution within a fixed memory budget.

**Online:** queries arrive one by one with unknown total count. We cannot bank on an uncertain future `q` to claim preprocessing is guaranteed to pay off. Practical strategies include:

1. Start by answering directly while tracking **actual query counts and lengths/costs**.
2. Estimate **remaining future queries** before data updates or session end; build an index only when expected remaining work justifies a fresh build.
3. Build **lazily** on the first query that truly justifies it, rather than eagerly at startup.
4. Reuse the index for subsequent queries; invalidate cleanly when data changes.
5. Enforce memory caps; release unused indices when appropriate.

**Sunk-cost trap:** queries already answered directly **have already paid their cost**. When deciding at time `t` whether to build an index, do not count past work as justification to build; only savings on **future queries** can pay back a new build. If building late, your historical total includes past direct work, while the build decision depends strictly on what **remains**.

A practical safeguard is defining a `P99` setup-time SLA and RAM budget before deciding. If a system must answer its first query within 10 ms, a multi-second preprocessing step may be disqualified **even if later throughput is higher**.

## 7. "Investment vs. Break-Even" Model with Concrete Numbers

Suppose a workload has:

- `n=100,000` static integers;
- `q` range-sum queries;
- Average scanned length `L` elements per query;
- Direct scan costs `L` units; building prefixes costs `n` units; querying via prefix costs `2` units.

| Scenario | `q` | `L` | Direct `q·L` | Prefix `n+2q` | Model conclusion |
| --- | ---: | ---: | ---: | ---: | --- |
| A few short ranges | 10 | 5 | 50 | 100,020 | Direct does far less work |
| A few dozen long ranges | 50 | 1,000 | 50,000 | 100,100 | Direct does less work |
| Many long ranges | 500 | 1,000 | 500,000 | 101,000 | Prefix does less work |
| Many tiny ranges | 10,000 | 2 | 20,000 | 120,000 | Direct does less work |
| Many medium ranges | 1,000 | 200 | 200,000 | 102,000 | Prefix does less work |

**Explanation:** total query count `q` alone cannot pick the winner; `L` and `n` shift the balance. A workload with 10,000 tiny queries may not need prefixes, while one with 500 long queries already pays back the build.

Table figures are **model units**, not exact CPU instruction counts or milliseconds. Real implementations also pay for checking query lengths, allocating `long[]`, computing prefixes, bounds checks, and cache effects.

### Don't compare by Big-O alone

A hash table offers expected `O(1)` lookup yet incurs memory overhead, boxing, and hashing; linearly scanning a handful of contiguous array elements is very CPU-cache friendly. An `O(n log n)` sort can require cloning and alter order, complicating a one-off search. Preprocessing optimizations tend to pay off **at large sizes and high reuse counts**, not for every `(n,q)`.

## 8. Java 17+ — Planner Selecting Direct Scan or Prefix for Offline Queries

The program below demonstrates a **verifiable** decision:

- Inputs are `int[] values` and a pre-known array of closed queries `[l,r]`.
- `directSum` scans the queried segment directly; `buildPrefix` constructs `long[]` and `prefixSum` answers in `O(1)`.
- `planAndAnswer` validates queries, computes `directUnits=∑(r−l+1)` and `prefixUnits=n+2q`, and chooses **PREFIX if and only if `directUnits>prefixUnits`**; otherwise **DIRECT**.
- Both branches return a **new answer array** and **never mutate the input**. This is a **unit-count decision model**, not a wall-clock profiler.
- When data mutates, old prefixes return stale values; the demo shows rebuilding or switching to an updatable structure is necessary.
- Includes exhaustive testing over all arrays of lengths `0..5` drawn from `−2,−1,0,1,2` and all valid ranges, cross-checking direct vs. prefix.

### Complete Java code

Save as **`PreprocessingCostDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class PreprocessingCostDemo {
    record Plan(String strategy, long directUnits,
                long prefixUnits, long[] answers) {}

    record CheckCount(int arrays, long intervals) {}

    static void checkRange(int[] values, int left, int right) {
        Objects.requireNonNull(values, "values");
        if (left < 0 || left > right || right >= values.length) {
            throw new IllegalArgumentException("invalid [left,right]");
        }
    }

    static long directSum(int[] values, int left, int right) {
        checkRange(values, left, right);
        long sum = 0L;
        for (int i = left; i <= right; i++) {
            sum += values[i];
        }
        return sum;
    }

    static long[] buildPrefix(int[] values) {
        Objects.requireNonNull(values, "values");
        long[] prefix = new long[values.length + 1];
        for (int i = 0; i < values.length; i++) {
            prefix[i + 1] = prefix[i] + values[i];
        }
        return prefix;
    }

    static long prefixSum(long[] prefix, int left, int right) {
        Objects.requireNonNull(prefix, "prefix");
        // Since prefix has length n+1, a valid range needs right<n.
        if (left < 0 || left > right || right + 1 >= prefix.length) {
            throw new IllegalArgumentException("invalid [left,right]");
        }
        return prefix[right + 1] - prefix[left];
    }

    // Queries known upfront: choose by estimated unit work.
    static Plan planAndAnswer(int[] values, int[][] queries) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(queries, "queries");

        long directUnits = 0L;
        for (int[] query : queries) {
            if (query == null || query.length != 2) {
                throw new IllegalArgumentException("query must have 2 ends");
            }
            int left = query[0], right = query[1];
            checkRange(values, left, right);
            directUnits += (long) right - left + 1L;
        }

        long prefixUnits = (long) values.length + 2L * queries.length;
        long[] answers = new long[queries.length];

        if (directUnits <= prefixUnits) {
            for (int i = 0; i < queries.length; i++) {
                answers[i] = directSum(
                    values, queries[i][0], queries[i][1]);
            }
            return new Plan("DIRECT", directUnits, prefixUnits, answers);
        }

        long[] prefix = buildPrefix(values);
        for (int i = 0; i < queries.length; i++) {
            answers[i] = prefixSum(
                prefix, queries[i][0], queries[i][1]);
        }
        return new Plan("PREFIX", directUnits, prefixUnits, answers);
    }

    // Generate all inputs of length 0..5 from 5 values;
    // verifies 3906 arrays and 53955 valid [l,r] intervals.
    static CheckCount checkSmallCases() {
        int variations = 1;
        int arrays = 0;
        long intervals = 0L;

        for (int n = 0; n <= 5; n++) {
            for (int encoded = 0; encoded < variations; encoded++) {
                int[] input = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    input[i] = code % 5 - 2;
                    code /= 5;
                }
                int[] before = input.clone();
                long[] prefix = buildPrefix(input);

                int[][] all = new int[n * (n + 1) / 2][2];
                int next = 0;
                for (int left = 0; left < n; left++) {
                    for (int right = left; right < n; right++) {
                        long actualDirect = directSum(input, left, right);
                        long actualPrefix = prefixSum(prefix, left, right);
                        if (actualDirect != actualPrefix) {
                            throw new AssertionError("mismatched sums");
                        }
                        all[next++] = new int[]{left, right};
                        intervals++;
                    }
                }

                Plan planned = planAndAnswer(input, all);
                for (int i = 0; i < all.length; i++) {
                    if (planned.answers()[i] !=
                            directSum(input, all[i][0], all[i][1])) {
                        throw new AssertionError("planner mismatch");
                    }
                }

                if (n > 0) {
                    int[][] repeated = new int[10][2];
                    for (int i = 0; i < repeated.length; i++) {
                        repeated[i] = new int[]{0, n - 1};
                    }
                    Plan plan = planAndAnswer(input, repeated);
                    long expected = directSum(input, 0, n - 1);
                    for (long answer : plan.answers()) {
                        if (answer != expected) {
                            throw new AssertionError("repeated mismatch");
                        }
                    }

                    // For 10 ranges of length n: 10*n > n+20 when n>=3.
                    String expectedMethod = n >= 3 ? "PREFIX" : "DIRECT";
                    if (!expectedMethod.equals(plan.strategy())) {
                        throw new AssertionError("wrong method");
                    }
                }

                if (!Arrays.equals(input, before)) {
                    throw new AssertionError("input was modified");
                }
                arrays++;
            }
            variations *= 5;
        }
        return new CheckCount(arrays, intervals);
    }

    public static void main(String[] args) {
        int[] values = {3, -1, 4, 1, 5, -9, 2, 6};
        int[] untouched = values.clone();

        int[][] few = {{0, 0}, {3, 4}, {5, 7}};
        Plan small = planAndAnswer(values, few);
        System.out.println(
            "Few: " + small.strategy()
            + " | direct=" + small.directUnits()
            + " | prefix=" + small.prefixUnits()
            + " | " + Arrays.toString(small.answers()));

        int[][] many = new int[10][2];
        for (int i = 0; i < many.length; i++) {
            many[i] = new int[]{2, 5};
        }
        Plan large = planAndAnswer(values, many);
        System.out.println(
            "Many: " + large.strategy()
            + " | direct=" + large.directUnits()
            + " | prefix=" + large.prefixUnits()
            + " | first=" + large.answers()[0]
            + ", last=" + large.answers()[9]);

        Plan none = planAndAnswer(values, new int[0][2]);
        System.out.println(
            "No queries: " + none.strategy()
            + " | direct=" + none.directUnits()
            + " | prefix=" + none.prefixUnits()
            + " | " + Arrays.toString(none.answers()));

        int[] mutable = values.clone();
        long[] stale = buildPrefix(mutable);
        mutable[3] += 10; // From 1 to 11.
        System.out.println(
            "Stale prefix [2,4]: " + prefixSum(stale, 2, 4));
        System.out.println(
            "Direct after update [2,4]: " + directSum(mutable, 2, 4));
        System.out.println(
            "Rebuilt prefix [2,4]: "
            + prefixSum(buildPrefix(mutable), 2, 4));

        System.out.println(
            "Input unchanged: " + Arrays.equals(values, untouched));

        CheckCount c = checkSmallCases();
        System.out.println(
            "Exhaustive: " + c.arrays()
            + " arrays, " + c.intervals() + " intervals OK");
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 PreprocessingCostDemo.java
java PreprocessingCostDemo
```

Expected stdout:

```text
Few: DIRECT | direct=6 | prefix=14 | [3, 6, -1]
Many: PREFIX | direct=40 | prefix=28 | first=1, last=1
No queries: DIRECT | direct=0 | prefix=8 | []
Stale prefix [2,4]: 10
Direct after update [2,4]: 20
Rebuilt prefix [2,4]: 20
Input unchanged: true
Exhaustive: 3906 arrays, 53955 intervals OK
```

### Meaning of the Results

- The `few` batch scans only **6 elements** across three queries, less than the **14 units** of prefixing in the model; it selects **DIRECT**.
- The `many` batch queries a length-4 range **10 times**, so direct costs **40 units** while prefixing costs **8+2×10=28**; it selects **PREFIX**. Because the exact same query repeats, caching that single range's result could be even better in practice, though not implemented in this two-strategy comparison.
- No queries: `q=0`, no reason to waste `n` steps building prefixes.
- When changing `a[3]` from `1` to `11`, the sum of `[2,4]` rises from `10` to `20`; **the stale prefix still returns `10`**. Rebuilding or maintaining an updatable structure is needed for the right answer.
- `checkSmallCases` generates `1+5+25+125+625+3125=3906` arrays, where the empty array has `0` valid ranges. Total checked intervals equal **53,955**, summing `5^n·n(n+1)/2` for `n=0..5`. Checks compare direct, prefix, and the planner; repeated queries also verify the `PREFIX` branch when favored by the model.
- The program never mutates the caller's array during planning, while the update demo operates on a **separate clone `mutable`**. Invalid ranges (out-of-bounds, `left>right`) and `null` inputs are explicitly rejected.

**Model boundary:** `directUnits` and `prefixUnits` are proxy unit counts, excluding the cost of **scanning the query batch to decide** (`O(q)`), input validation, `long[]` memory allocation, and CPU cache effects. Calling a planner once on a tiny query batch can make planning itself cost more than just answering directly per contract instead of running an optimizer.

## 9. How to Measure Fairly Across Multiple Options

When making real-world performance decisions for an application, measure **the full workload and lifecycle**, not just a single lookup:

1. **Characterize the workload:** what are `n`, `q` per session, the distribution of `L_i`, query repetition, and update timing?
2. **Keep outputs and contracts identical:** both versions must produce identical exact answers; never compare an input-mutating option against an input-preserving option without counting the copy cost.
3. **Measure end-to-end time:** include data ingestion, allocation, index construction, querying, update maintenance, and cleanup if needed.
4. **Measure both latency and throughput:** does the first answer meet SLA? After warm-up, are a thousand queries faster?
5. **Track resources:** peak RAM, allocation rate, GC pauses, cache size, and per-session index multiplication.
6. **Test varied distributions:** few/many queries, short/long ranges, hits/misses, duplicate values, near-boundary inputs, static/dynamic data.
7. **Repeat measurements properly:** JVM has JIT/warm-up and GC; run multiple iterations, separate setup from timed code, and prevent dead-code elimination. For rigorous Java benchmarking, consider tools like JMH.
8. **Apply system constraints:** an option 5% faster that uses double the RAM may be unacceptable when running hundreds of concurrent sessions.

**Benchmarks never replace correctness proofs.** Reading a stale prefix can look "fast" while returning wrong numbers. Verify outputs on updated data before trusting timings.

## 10. Common Conceptual and Implementation Mistakes

**Mistake 1 — Looking only at `O(1)` per query.** Total cost must include `O(n)` or `O(n log n)` build, space, and query count. A single query can be cheaper directly.

**Mistake 2 — Treating every direct query as `O(n)`.** Summing a segment of length `L` scans `O(L)`, not always the whole array. Query-length distribution shifts the break-even point.

**Mistake 3 — Counting past queries to "pay off" an index built now.** Past queries already ran and cannot be retroactively sped up. Present build decisions must weigh **future** savings.

**Mistake 4 — Using global system `n` and `q` instead of per-version lifetimes.** Every update can force index maintenance or rebuilding. Old indices do not auto-sync with new data.

**Mistake 5 — Ignoring the memory budget.** An `O(n log n)` sparse table or object-heavy hash map may exceed RAM despite fast theoretical queries.

**Mistake 6 — Comparing options while omitting copy costs.** If sorting must not mutate input, a clone is needed; preserving original indices also requires index maps or wrapper structs.

**Mistake 7 — Using `HashSet` to count frequencies.** Sets record presence only; multiplicities require a counting map or another structure.

**Mistake 8 — Forgetting to invalidate caches and prefixes.** Pre-update results turn wrong; versioning or updatable structures are needed.

**Mistake 9 — Asserting `HashMap` is always `O(1)`.** Lookups are expected `O(1)` under standard hashing assumptions; collisions, hash cost, key types, and implementation affect performance.

**Mistake 10 — Always choosing an index for every input.** Systems with varying query counts, segment lengths, and update rates may need decision thresholds, lazy builds, or fallback strategies.

**Mistake 11 — Not spotting identical repeated queries.** When the exact same question repeats on static data, memoization/caching avoids recomputation with lower setup than a full-array index.

**Mistake 12 — Confusing unit models with real execution time.** `∑L_i>n+2q` is purely an illustrative assumption. Never claim it as the exact optimal threshold for every JVM and CPU.

## 11. Self-Practice Exercises

**Exercise 1 — Finding the break-even point.** Given `n=120,000` elements and range-sum queries scanning an average of `L=302` elements each. Use the `P=n, F=2` model to compute the minimum integer query count where prefixing uses fewer units than scanning.

*Hint:* `q>120,000/(302−2)=400`, so from **401 queries** onward.

**Exercise 2 — Many ultra-short queries.** Given `20,000` queries, each asking for just a single element. Why doesn't "`O(1)` prefix vs. `O(1)` direct" justify building prefixes? Compute both totals in the unit model.

**Exercise 3 — Frequently mutating data.** A `100,000`-element array sees `100` queries and `100` point updates interleaved. Compare direct scanning, rebuilt prefixes, Fenwick tree, and segment tree. What additional query-length distribution details are needed to decide?

**Exercise 4 — Multi-key search.** On an unsorted array, compare linear search, copy + sort + binary search, and `HashSet` when `q=1` vs. `q=100,000`. If the **first occurrence index of a value** is needed, which strategy must change?

**Exercise 5 — Stale prefix.** Given `a=[3,-1,4,1,5,-9,2,6]`, build prefixes, then add `10` to `a[3]`. Compute `[2,4]` using the stale prefix, the updated array, and a rebuilt prefix; explain the difference.

**Exercise 6 — Break-even across mixed query groups.** A session has `30` length-2 queries and `300` length-500 queries on an array of length `100,000`. Compute `∑L_i` vs. `n+2q`; pick the winning approach in the model, and explain why caching matters if ranges repeat.

**Exercise 7 — Indices and memory.** Why should a range-minimum sparse table only be considered for static data, many queries, and ample RAM? Compare with a segment tree when single elements change.

**Exercise 8 — Online policy.** An API receives sporadic queries and data can mutate anytime. Sketch a workload counter and a rule predicting **remaining query** benefit before lazy-building. Propose an invalidation strategy when data updates.

**Exercise 9 — Empirical measurement.** Design two workloads with identical `n` and `q` but different range-length distributions. Measure end-to-end build, query, and update costs while logging correctness; why is a benchmark timing only queries after pre-building prefixes biased?

## 12. Preprocessing Selection Checklist

Before turning a direct solution into a preprocessed structure, answer sequentially:

1. **Query spec:** what is computed, on what ranges, can it stop early, and must answers reflect the latest data version?
2. **Usage scale:** how large is `n`, how many queries `q` occur **before an update/invalidation**, what are query lengths and repetition rates?
3. **Total cost:** have you compared `P + ∑F_i + maintenance/rebuild` against `∑D_i`? Is there a real positive break-even point?
4. **Memory:** does the index need `O(n)`, `O(n log n)`, or more? Are input copies, object wrappers, or concurrent snapshots required?
5. **Mutability:** are updates incremental, full-rebuild, or suited to Fenwick/segment trees? When does cached data go stale?
6. **Input contract:** does preprocessing sort/mutate original inputs, shifting indices or order? Must inputs be copied first?
7. **Offline vs. online:** are future queries known? If not, lazy-building must rely on predicted future queries rather than sunk past work.
8. **Real performance:** have cold-start latency, throughput, RAM, cache, GC, and fair representative benchmarks been checked?
9. **Simpler option:** a few small queries can be solved directly or cached per query; do not build an index just because you can.
10. **Correctness testing:** have you cross-checked against a direct oracle on empty arrays, single elements, negatives, short/long ranges, updates, and boundary cases?

**Completion criteria:** you can formulate **`P+qF<qD`**, compute workload break-even points, distinguish build cost from query cost, recognize when **short scans / few queries / frequent updates** make preprocessing wasteful, and pick an appropriate strategy backed by verified correctness, memory accounting, and end-to-end cost.