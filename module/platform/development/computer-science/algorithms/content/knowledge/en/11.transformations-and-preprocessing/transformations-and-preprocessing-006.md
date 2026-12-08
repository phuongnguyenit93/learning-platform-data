# Caching Intermediate Results and Time–Space Trade-Offs

## 1. The Idea: Precomputing or Memoizing to Avoid Redundant Work

In many algorithmic problems, the same computation may be performed **many times on the same data**. Instead of recomputing from scratch for every query, we can store an intermediate result and reuse it. This shifts part of the cost from **subsequent processing time** to **preprocessing time and memory capacity**.

For example: given an integer array `a` of size `n`, answer `q` range-sum queries over `[l,r)`.

- Without preprocessing: each query sums elements one by one, taking `O(r-l)`, worst-case `O(n)`.
- With a **prefix sums** array: built once in `O(n)` time and `O(n)` memory, after which each range sum takes two reads and one subtraction, `O(1)`.
- If the array mutates continuously, stored prefix sums can go **stale**; we must rebuild, update affected entries, or pick a different dynamic data structure.

Therefore, the question is not just "which approach is faster?" but: **faster for which operations, at what cost in memory and maintenance, and does the data stay unchanged long enough to be reused?**

In the topic of **transformations and preprocessing**, intermediate results can be prefix sums, lookup tables, dynamic programming tables, search indices, statistical arrays, normalized states, or any representation that makes subsequent operations cheaper.

## 2. Common Ways to Store Intermediate Results

| Technique | What is stored? | When is it useful? | Points to watch out for |
| --- | --- | --- | --- |
| **Precomputation** | Set of results likely needed in the future | Many queries on the same dataset | May compute many states that are never queried |
| **Memoization** | Results of subproblems actually encountered | Recursion with overlapping subproblems | Needs a complete cache key and control over mutating state |
| **Tabulation** | States filled in dependency order | Dynamic programming needing many related values | May require the full table even if only one value is asked |
| **Prefix/suffix aggregates** | Sums, counts, min/max, or aggregates of prefixes/suffixes | Range queries, boundary splits | Must prove which merges support `O(1)` queries |
| **Lookup table / index** | Positions, frequencies, mappings from values to position lists | Repeated searches or lookups | Uses memory and update cost when data mutates |
| **Materialized result** | Output of an expensive transformation step | Multiple stages reusing the same output | Risks serving stale data if invalidation is forgotten |
| **Bounded cache** | A selected subset of results | Large datasets where keeping everything is impossible | Involves cache misses, eviction, and management overhead |

**Memoization** typically starts from a subproblem solver function, computing only when called. **Tabulation** proactively iterates over states in order so dependencies are already ready. Both can implement dynamic programming when subproblems overlap; they are not alternate names for every form of preprocessing.

**Storing intermediate results differs from storing input data**: a copy of the input does not necessarily speed up queries. A representation adds value when it retains the **exact information sufficient to answer the target operation**, such as a prefix table for range sums or an index map for key lookups.

## 3. Trade-Off Model: Build, Query, Update, and Memory Costs

Let:

- `n`: size of the original data.
- `q`: number of queries to handle.
- `u`: number of times the data mutates.
- `B(n)`: time to build the preprocessed structure.
- `Q(n)`: time for one query after preprocessing.
- `U(n)`: time to process one update.
- `S(n)`: auxiliary memory to maintain the structure.
- `R_i`: time to answer the `i`-th query directly without stored results.

Total cost comparison:

~~~text
Without storing results:
    T_direct = sum_{i=1..q} R_i + original_data_update_cost

With preprocessing:
    T_preprocessed = B(n) + q * Q(n) + u * U(n)
    Extra_memory   = S(n)
~~~

This is a **model**, not an automatic formula applicable to every problem. If queries vary in length, you cannot mechanically replace every `R_i` with `O(n)`. If updates change `n`, the cost and space functions can change over time.

### When does preprocessing break even?

For range sums on an immutable array:

- Direct scan: total cost is the sum of queried range lengths, `O(Σ(r_i-l_i))`.
- Prefix sums: `O(n)` build, then `O(q)`, `O(n)` memory.

If `q` is very large and ranges are typically long, prefix sums pay off noticeably. If there is only a single short-range query, allocating `n+1` prefix elements can cost more than scanning directly. If `q=0`, do not build the table only to discard it unused, unless serving another goal.

To illustrate, suppose `n=100,000` and `q=100,000` queries, each spanning roughly `n/2`: scanning takes roughly `5×10⁹` additions; prefix sums scan `n` elements once, followed by a few operations per query. These figures are **illustrative operation counts**, not real runtime benchmarks; allocation overhead, CPU caching, and VM execution also affect speed.

**There is no rule saying "more memory is always faster."** Increased memory can trigger GC pressure, hurt CPU locality, or exceed RAM limits. Account for the cost of reading/writing the stored table itself, not just Big-O.

## 4. Prefix Sums: Classic Example of Lossless Transformation for the Target Query

Given `a[0..n-1]`, build a `long` `prefix` array with `n+1` elements:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + a[i]           (0 <= i < n)

sum(l, r) = prefix[r] - prefix[l]        (0 <= l <= r <= n)
~~~

Here `[l,r)` is **half-open**: covering indices `l` through `r-1`. An empty range `[l,l)` sums to 0. If the problem specifies **closed** ranges `[l,r]`, the formula is `prefix[r+1]-prefix[l]`, with `0≤l≤r<n`.

Example:

~~~text
a      = [ 3, -1,  4,  2, -2 ]
prefix = [ 0,  3,  2,  6,  8,  6 ]

sum(1,4) = prefix[4] - prefix[1] = 8 - 3 = 5
sum(0,5) = prefix[5] - prefix[0] = 6 - 0 = 6
sum(3,3) = prefix[3] - prefix[3] = 0
~~~

### Why is the formula correct?

`prefix[r]` is `a[0]+...+a[r-1]`. `prefix[l]` is `a[0]+...+a[l-1]`. Subtracting the two cancels every element before `l`, leaving precisely the elements in `[l,r)`. This is algebraic cancellation and works regardless of positive, negative, or duplicate numbers.

**Complexity:** `O(n)` build, `O(1)` per query, `O(n)` extra memory for `prefix`. Use `long` when summing `int`s to avoid `int` overflow. Casting to `long` **after summing in `int`** does not fix overflow.

### Prefix sums are a snapshot of data at build time

If you build `prefix` and later change `a[1]` from `-1` to `100`, the old `prefix` **does not update automatically**. The query `[0,5)` still returns `6` even though the new sum is `107`. State the API contract clearly:

- **Immutable snapshot:** the table/results strictly reflect the build-time state; build a new snapshot if inputs change.
- **Dynamic view:** when values change, update the structure according to valid rules before allowing new queries.
- **Versioned reads:** attach a version to cached tables, rejecting or rebuilding when the input version differs.

An especially dangerous bug is **returning a plausible-looking yet stale value**. Tests should deliberately mutate inputs after preprocessing to verify this contract.

## 5. Other Preprocessed Aggregates and Their Limits

### Prefix count and frequency tables

For a Boolean predicate like `a[i] > 0`, convert each element to `0/1` and take prefix sums to answer how many elements are positive in `[l,r)` with two reads. To count occurrences of each value `x` across many ranges, you can build per-value prefix tables **when the value domain is small**; storage reaches `O(nR)` for `R` values, which is unsuitable when keys are numerous or sparse.

A global frequency `HashMap` quickly answers "how many times does `x` appear in the whole array?", but **cannot directly answer frequency in `[l,r)`**. For range frequency queries, you can store a **sorted list of positions** per key and use binary search to count positions inside the range; a query for key `x` then takes `O(log f_x)` instead of an `n×R` table, where `f_x` is that key's frequency.

### 2D prefix sums

For an `H×W` matrix, build `P` of size `(H+1)×(W+1)` such that `P[r][c]` is the sum of the rectangle from top-left down to just before row `r` and column `c`:

~~~text
P[r+1][c+1] = value[r][c]
            + P[r][c+1] + P[r+1][c] - P[r][c]

sumRowsCols(r1,r2,c1,c2)
    = P[r2][c2] - P[r1][c2] - P[r2][c1] + P[r1][c1]
~~~

The query covers rows `[r1,r2)` and columns `[c1,c2)`. `O(HW)` build, `O(1)` per rectangle query, `O(HW)` space. Manage boundaries and numeric types carefully; a single sign error in inclusion–exclusion corrupts many queries.

### Preprocessing min/max on static arrays

Taking `min` has no inverse operation like `"min(prefix[r]) - min(prefix[l])"`. Thus, you **cannot** apply prefix subtraction to get the minimum of an arbitrary range.

A **sparse table** on a static array uses `O(n log n)` time and space for preprocessing, then answers range min/max queries in `O(1)` by exploiting the **idempotence** of min/max (combining the same element multiple times does not change the result). However, combining two **overlapping** segments for min/max cannot be copied over to sums, because overlapping elements would be double-counted. For static range sums, prefix sums are simpler.

### Normalization and key mapping

Preprocessing can also transform values or keys into more convenient forms:

- **Coordinate compression:** map distinct values to ranks `0..u-1`, enabling arrays/Fenwick trees instead of allocating across wide numeric domains.
- **Position tables:** map key `x` to its occurrence indices for repeated key-based queries.
- **Graph preprocessing:** build adjacency lists or suitable indices to traverse neighbors faster than scanning all edges repeatedly.

Every transformation pays off only when it **preserves the information and order relations needed downstream**. If compression/indexing discards required details, queries may become unsolvable.

## 6. Memoization: Storing Subproblem Results Only When Requested

Consider Fibonacci with `F(0)=0, F(1)=1, F(n)=F(n-1)+F(n-2)` for `n≥2`.

**Naive recursion** repeatedly evaluates identical states:

~~~text
fib(5)
  fib(4)
    fib(3)
      fib(2)
      fib(1)
    fib(2)
  fib(3)
    fib(2)
    fib(1)
~~~

In the call tree, `fib(3)` and `fib(2)` appear multiple times. With constant-time addition, the naive version takes exponential time in `n` (upper-bounded by `O(2^n)`), despite having only `n+1` distinct states.

**Memoization** stores `fib(k)` after its first computation:

~~~text
fib(n):
    if n <= 1: return n
    if fib(n) is in cache: return cache[n]
    cache[n] = fib(n-1) + fib(n-2)
    return cache[n]
~~~

Now each state `k` is computed from its dependencies once: `O(n)` time, `O(n)` cache space; with recursion, the call stack also reaches depth `O(n)` in this case.

### Cache keys and empty/zero values

A cache key must capture **the complete state the result depends on**. For simple Fibonacci, `n` suffices. For a path function depending on graph, destination vertex, blocked edge set, and graph version, storing only "start vertex" as the key is invalid when those other parameters vary.

Never treat result value `0` as "not yet computed" if **`0` is a valid result**. Use a separate `boolean computed[]` array, `Optional`, a sentinel guaranteed outside the result domain, or `Map.containsKey`. In the Java code below, every `F(n)` is non-negative, so `-1L` serves as the sentinel **within the bounded `n` range**, and `cache[0]=0` is properly recognized as computed.

### Tabulation and space optimization

For Fibonacci, tabulation iterates from `i=2` up to `n`:

~~~text
dp[0] = 0; dp[1] = 1
for i=2..n:
    dp[i] = dp[i-1] + dp[i-2]
~~~

A full `dp` table takes `O(n)` memory if many `F(k)` values must be queried. Yet **if only `F(n)` is needed**, retaining just the last two numbers uses `O(1)` memory and `O(n)` time. Thus "trading space for time" does not always mean increasing memory: when full history is unnecessary, **state compression** maintains fast runtime with minimal space.

**Numeric bounds:** Fibonacci grows very rapidly. In Java signed `long`, `F(92) = 7,540,113,804,746,346,429` fits; `F(93)` overflows `Long.MAX_VALUE`. The following example bounds `n≤92`. Larger `n` requires `BigInteger` or another suitable formula/algorithm, including big-integer arithmetic cost.

## 7. Caching vs. Precomputing: Query Coverage Decides

There are three distinct workload patterns:

1. **Few, unpredictable queries:** on-demand memoization avoids filling state entries that are never used.
2. **Many queries covering nearly the whole domain:** full tabulation or precomputation avoids dynamic lookup overhead, reduces recursion depth, and simplifies later queries.
3. **Repeated queries concentrated on a few hot keys:** a bounded cache retains hot results while accepting recomputation on cache misses.

For example, consider a service answering "is integer `x` prime?":

- For a few very large `x` values, testing each `x` individually can be cheaper than building a table up to a huge limit.
- For many queries `x` within `[0,M]` with moderate `M`, **Sieve of Eratosthenes** preprocessing in `O(M log log M)` time and `O(M)` space followed by `O(1)` table lookups makes sense.
- If data or query definitions change across versions, the precomputed table needs an update policy.

A computation may involve **external lookups** or randomness; caching without context/version can break reproducibility. Functions with side effects (sending notifications, writing to databases) cannot be automatically memoized like pure functions without altering semantics.

## 8. Trade-Offs When Data Updates

Prefix sums shine on **static arrays**, yet become expensive on **dynamic arrays**:

- Adding `delta` to `a[i]` requires adding `delta` to every `prefix[j]` with `j>i`.
- Fixing the entire prefix array on every update takes `O(n)` per update.
- Rebuilding from scratch after every change also takes `O(n)` each time.

When updates and range-sum queries interleave frequently, consider:

| Structure | Build | Range sum query | Point update | Auxiliary space |
| --- | --- | --- | --- | --- |
| Direct scan | `O(1)` extra | `O(range length)` | `O(1)` | `O(1)` |
| Static prefix sums | `O(n)` | `O(1)` | `O(n)` if maintained eagerly | `O(n)` |
| Fenwick tree (BIT) | `O(n)` linear build, or `O(n log n)` point inserts | `O(log n)` | `O(log n)` | `O(n)` |
| Sum segment tree | `O(n)` | `O(log n)` | `O(log n)` | `O(n)` |

Fenwick trees and segment trees are not **simpler** than prefix sums; they add update logic to trade `O(1)` static queries for `O(log n)` queries and `O(log n)` updates. That is a different trade-off, optimized for the **mix of operations actually occurring**.

### Batch updates and offline processing

If many queries occur between bursts of updates, **batch rebuilding** works: after each batch of changes, rebuild the table once to serve many queries against the new snapshot. Whether this pays off depends on rebuild frequency, queries per batch, synchronization cost, and latency budgets.

If **all queries are known before execution** (offline), we can often sort, group, or reorder processing to use less memory or time. If queries arrive online and demand immediate answers, you cannot arbitrarily buffer them for later.

**Never "patch" a preprocessed table ad-hoc** without proving exactly which cells are affected by a change; silent data corruption is much harder to catch than accepting a slower algorithm.

## 9. Cache Correctness: Never Let Intermediate Results Become a Source of Bugs

Storing results saves time, yet introduces risks that direct recomputation avoids.

### Cache keys must be complete

If function `f` depends on `(x,y,version)`, a cache key containing only `x` returns wrong results when `y` or `version` differs. If `f` depends on configuration, units, locale, or rounding modes, those factors affect the output too.

For instance, `normalizeName(text, locale, strength)` cannot use `text` alone as the cache key when `locale` or case/accent sensitivity varies. Likewise, caching `shortestPath(start,end,graph)` must include the **graph version** if edges or weights can change.

### Invalidation and data lifecycle

Answer clearly: when inputs change, who marks old cache entries invalid? Common mechanisms:

- **Immutable snapshot:** the table serves the exact data version from creation time; new data requires creating a new snapshot.
- **Versioned cache:** keys include a version, or changing data explicitly purges affected entries.
- **Update-through:** update operations directly maintain auxiliary indices/tables, as in a Fenwick tree.
- **TTL/LRU:** cap lifetime or entry count to limit staleness and RAM usage. TTL **does not guarantee** strict consistency.

A result table can be valid when built yet wrong when read; that is a **state synchronization bug**, not a formula bug.

### Mutable data and modifiable objects

If a cache retains a reference to an array or `List` that external callers can mutate, later reads can return altered content without notifying the cache. Options include defensive copying, immutable objects, copy-on-write, or an API contract ("caller must not mutate"); each carries distinct costs and guarantees.

**Concurrency:** `HashMap` and plain arrays are not safe under concurrent mutations from multiple threads. `ConcurrentHashMap` provides thread safety for individual map operations, yet does not automatically make multi-step algorithms atomic. Cache stampedes (multiple threads simultaneously computing the same missing entry) also warrant attention when computations are expensive.

### Access order and memory footprint

An unbounded cache grows steadily with unique keys, increasing GC pressure and risking out-of-memory errors. When entry counts grow large, decide:

- Store all states, or only hot states?
- Use a direct array for dense, small key domains, or `HashMap` for sparse keys?
- What is the per-entry footprint including key, value, object headers, and hash table nodes?
- Is LRU/LFU eviction or TTL needed? Each policy adds operational overhead and does not fit every workload.

Do not compare `O(n)` against `O(n)` without checking whether actual memory multipliers differ dramatically.

## 10. Java 17 Example: Prefix Snapshot and Fibonacci Memoization

The following program illustrates two distinct ways of storing intermediate results:

1. **`PrefixSnapshot`** precomputes all prefix sums in a `long[]` array, answering half-open range sums in `O(1)`. It retains no reference to the input array, so it acts as a **snapshot** at construction time.
2. **`FibonacciMemo`** computes only states actually requested through recursion, storing them in `cache[]` so later requests avoid recomputation.

Save as **`IntermediateResultsDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class IntermediateResultsDemo {
    static final class PrefixSnapshot {
        private final long[] prefix;

        PrefixSnapshot(int[] values) {
            Objects.requireNonNull(values, "values");
            prefix = new long[values.length + 1];
            for (int i = 0; i < values.length; i++) {
                prefix[i + 1] = prefix[i] + values[i];
            }
        }

        // Sum of [from, to), where 0 <= from <= to <= n.
        long sum(int from, int to) {
            int n = prefix.length - 1;
            if (from < 0 || to < from || to > n) {
                throw new IllegalArgumentException(
                        "require 0 <= from <= to <= n");
            }
            return prefix[to] - prefix[from];
        }
    }

    static final class FibonacciMemo {
        private final long[] cache = new long[93]; // F(0)..F(92).
        private int computedStates = 0;

        FibonacciMemo() {
            Arrays.fill(cache, -1L); // F(n) is non-negative; -1 is sentinel.
            cache[0] = 0L;
            cache[1] = 1L;
        }

        long fib(int n) {
            if (n < 0 || n > 92) {
                throw new IllegalArgumentException("n must be in [0,92]");
            }
            return compute(n);
        }

        private long compute(int n) {
            if (cache[n] >= 0) {
                return cache[n];
            }
            long value = compute(n - 1) + compute(n - 2);
            cache[n] = value;
            computedStates++;
            return value;
        }

        int computedStates() {
            return computedStates;
        }
    }

    public static void main(String[] args) {
        int[] values = {3, -1, 4, 2, -2};
        PrefixSnapshot snapshot = new PrefixSnapshot(values);

        System.out.println("sum [0,5) = " + snapshot.sum(0, 5));
        System.out.println("sum [1,4) = " + snapshot.sum(1, 4));
        System.out.println("sum [3,3) = " + snapshot.sum(3, 3));

        values[1] = 100; // Mutate original data; snapshot is unchanged.
        System.out.println("old snapshot = " + snapshot.sum(0, 5));
        PrefixSnapshot updated = new PrefixSnapshot(values);
        System.out.println("new snapshot = " + updated.sum(0, 5));

        FibonacciMemo memo = new FibonacciMemo();
        System.out.println("fib(10) = " + memo.fib(10) +
                "; computed = " + memo.computedStates());
        System.out.println("fib(8) = " + memo.fib(8) +
                "; computed = " + memo.computedStates());
        System.out.println("fib(12) = " + memo.fib(12) +
                "; computed = " + memo.computedStates());

        try {
            snapshot.sum(4, 2);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid range: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac IntermediateResultsDemo.java
java IntermediateResultsDemo
~~~

**Exact stdout:**

~~~text
sum [0,5) = 6
sum [1,4) = 5
sum [3,3) = 0
old snapshot = 6
new snapshot = 107
fib(10) = 55; computed = 9
fib(8) = 21; computed = 9
fib(12) = 144; computed = 11
invalid range: require 0 <= from <= to <= n
~~~

### Why Are These Numbers Correct?

- `PrefixSnapshot` builds `prefix=[0,3,2,6,8,6]`. Hence `sum(0,5)=6`; `sum(1,4)=prefix[4]-prefix[1]=8-3=5`; `sum(3,3)=0`.
- After changing `values[1]` from `-1` to `100`, the true total increases by `101` to `107`. The old snapshot reflects the build-time data and returns `6`. A newly constructed snapshot returns `107`.
- With `memo`, `F(0)=0` and `F(1)=1` are prefilled; computing `F(10)` evaluates nine new states `F(2)..F(10)` for the first time. Querying `F(8)` hits the cache, keeping the counter at `9`. Querying `F(12)` only computes `F(11)` and `F(12)`, raising the counter to `11`.
- `sum(4,2)` is invalid because the upper bound is less than the lower bound, so it is intentionally rejected. No out-of-bounds array access occurs.

### Complexity and Lifecycle

| Component | First build/compute | Subsequent queries | Auxiliary memory |
| --- | --- | --- | --- |
| `PrefixSnapshot` on `n` elements | `O(n)` | `O(1)` per range sum | `O(n)` |
| `FibonacciMemo` for `n≤92` | `O(n)` on first pass over needed states | `O(1)` if cached | `O(n)` states and `O(n)` stack in general `n` |

In `FibonacciMemo`, `cache` has fixed length 93 because `n` is bounded; in general algorithmic analysis, if `n` is an arbitrary large parameter with a sufficiently wide numeric representation, `O(n)` states and `O(n)` recursion stack depth can occur. The example code **does not** automatically extend `long` limits by enlarging the cache array.

Even though `PrefixSnapshot` holds no reference to `values`, it still holds **results computed from the old `values`**. That is an explicit snapshot design, not a cache that auto-detects source mutations.

## 11. Common Pitfalls in Time–Space Trade-Offs

1. **Storing results while ignoring build cost:** claiming `O(1)` queries while omitting `O(n)` preprocessing and `O(n)` space.
2. **Ignoring query count and query length:** building prefix sums for a single tiny query may not pay off.
3. **Mixing up range conventions:** `[l,r]` and `[l,r)` use different prefix formulas; easy off-by-one bugs.
4. **Overflowing before storing:** an `int` accumulator can overflow; use `long` from the start.
5. **Applying prefix subtraction to min/max:** `min` has no inverse operation like addition.
6. **Treating a cache as always up to date:** forgetting invalidation/rebuilds when the source changes.
7. **Incomplete cache keys missing parameters or version:** returning results from a different problem sharing partial keys.
8. **Using `0` as a sentinel when `0` is a valid answer:** misinterpreting cached state.
9. **Memoizing impure functions without accounting for side effects:** skipping required actions.
10. **Unbounded caches:** exhausting RAM and increasing GC overhead, potentially slower than recomputation.
11. **Retaining the entire DP table when only the last two states are needed:** missing memory optimization opportunities.
12. **Concurrent cache reads/writes without synchronization:** race conditions, inconsistent data, or duplicate computation.
13. **Using static prefix sums for dynamic data:** updating one element without maintaining affected prefix entries.
14. **Assuming all preprocessing is `O(n)`:** 2D tables take `O(HW)`, sparse tables take `O(n log n)`, and value-position tables can take `O(nR)`.

**Sound mindset:** always state costs across all four dimensions — **build, query, update, and storage** — along with a data-version contract. A query's standalone Big-O does not capture the whole problem.

## 12. Property-Based Testing and Edge Cases

### For prefix sums

- For all `0≤l≤r≤n`, `sum(l,r)` must equal the direct loop sum of `a[l..r-1]` at snapshot creation time.
- `sum(l,l)=0`; `sum(0,n)=` total array sum.
- For `0≤l≤m≤r≤n`, `sum(l,r)=sum(l,m)+sum(m,r)`.
- An empty array has `prefix=[0]`, so `sum(0,0)=0`; never read `a[0]`.
- Arrays with negative numbers, zeros, and duplicates must remain accurate.
- When original data is mutated, old snapshots must keep returning **the exact old data**, rather than changing with the array.
- Invalid ranges (`l<0`, `r>n`, `l>r`) must be rejected per contract without out-of-bounds reads.

### For memoization

- Fibonacci `n=0` returns `0`, `n=1` returns `1`, `n=10` returns `55`, `n=12` returns `144`.
- Repeatedly querying the same `n` does not increment newly computed states.
- Querying a larger `n` followed by a smaller already-computed `n` does not re-run recursion.
- Out-of-bounds `n` (`<0` or `>92`) must be rejected before accessing the cache.
- Avoid confusing `0` or `1` with "uncomputed."

### Sample Test Matrix

| Scenario | Key expected outcome |
| --- | --- |
| `a=[]` | `PrefixSnapshot.sum(0,0)=0` |
| `a=[5]` | `sum(0,1)=5`, `sum(1,1)=0` |
| `a=[3,-1,4,2,-2]` | `sum(1,4)=5`, `sum(0,5)=6` |
| `a=[Integer.MAX_VALUE,Integer.MAX_VALUE]` | Sum is `4294967294` (`long`), no `int` overflow |
| `a=[-9,-4,-7]` | Prefix and prefix differences yield correct negative sums |
| Mutate `a[1]` after snapshot creation | Old snapshot unchanged; rebuild to reflect new data |
| `fib(10)` then `fib(8)` | Computed-state counter does not increase |
| `fib(92)` | `7540113804746346429`, fits in `long` |
| `fib(93)` | Rejected; does not return signed-overflow garbage |
| `sum(l,r)` with `l>r` | Throws `IllegalArgumentException` |

When writing randomized tests, compare many range queries against a simple `O(n)` reference on small arrays. For larger tables/graphs, test **lifecycle checkpoints**: before updates, immediately after updates, after rebuilds, and under concurrent reads (if supported by design).

## 13. Practice Questions and Selection Checklist

1. Given `a=[2,-3,5,1,4]` and range-sum queries `[0,5)`, `[1,4)`, `[2,2)`. Construct the prefix array by hand and compute each answer; state the half-open range rule clearly.
2. A 100,000-element array receives 10 short-range queries during a single operation. Compare the cost with 100,000 long-range queries on the same array; when does building prefix sums pay off?
3. When adding `delta` to `a[i]`, which prefix elements must be updated? Compare against a Fenwick tree when 10,000 updates interleave with 10,000 queries.
4. Write memoization for counting ways to climb stairs taking steps of 1 or 2, paying attention to base cases and overflow. If a state consists of `(i,remaining)`, what key should be used?
5. Compare memory usage between a full DP table and rolling state variables when only the final result is required. Give a scenario where retaining the table is mandatory for path reconstruction.
6. For counting occurrences of `x` across many ranges, compare per-value prefix tables, a `HashMap` storing position lists, and direct scanning. Why is an `n×R` prefix table unsuitable when `R` is very large?
7. An application caches query results after underlying data has changed. Propose a version key, invalidation, or snapshot approach; how are silent stale results caught in tests?
8. Given a `3×4` 2D array, build 2D prefix sums by hand and apply the four corners to get a rectangle sum; prove inclusion–exclusion avoids double counting.

**Checklist when deciding to trade space for time:**

- Which queries repeat? How many queries are there, and what is their direct computation length/cost?
- What intermediate result can accurately answer those queries? What is its formula or invariant?
- How does `B(n)+qQ(n)+uU(n)` compare to the direct approach? Does `S(n)` fit within RAM limits?
- Does data mutate after preprocessing? What is the invalidation, rebuild, or versioning policy?
- Must all states be kept, or only a few recent states or hot keys?
- Have empty cases, boundary indices, overflow, concurrency, and data type mismatches been tested?

**Conclusion:** caching intermediate results is the technique of **trading repeated computation for reusable data**. Prefix sums, memoization, tabulation, and indices can all reduce query time, yet efficiency and correctness depend on **reuse count, state structure, memory budget, and synchronization when data changes**. Adding a cache is not automatically optimal; optimization means storing the exact information needed to serve the actual workload.