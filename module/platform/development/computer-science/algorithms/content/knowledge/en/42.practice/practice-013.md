# Comparing Multiple Solutions Under the Same Input–Output Contract

## 1. Why Compare Under the Same Contract?

An algorithmic problem may have many correct solutions, yet they can differ dramatically in runtime, memory, scalability, and implementation complexity. To compare fairly, you must first ensure **every solution is solving the exact same problem**.

One solution uses closed endpoints `[L,R]` while another uses `[L,R)`; one returns any valid witness while another returns the first position; one accepts negatives while another assumes non-negative values. Even if all are called "range queries", they do not necessarily share a contract.

An **input/output contract** specifies precisely:
- Input data, types, value domains, and size bounds.
- Operations and the order in which they arrive.
- Semantics of each query, including index base and endpoint conventions.
- Required outputs, output ordering, and boundary handling.
- Mandatory preconditions for correctness.

Only after fixing the contract can we ask: which solution is correct, which is faster for which workload, which uses less memory, which is easier to maintain, and what implementation risks exist?

This lesson uses a single contract—**range sums on a static array**—to compare three approaches: direct scan, prefix sums, and Fenwick Tree. All three accept the same `long[]`, the same list of inclusive `[L,R]` queries, and return a `long[]` in the original query order.

## 2. Write the Contract Before Writing Solutions

Example contract used throughout:

~~~text
Input:
  n: number of elements, n >= 0
  a: long array of n elements
  q: number of queries, q >= 0
  queries: q pairs (L,R), 0 <= L <= R < n

Operation:
  SUM(L,R) = a[L] + ... + a[R]
  Inclusive endpoints, 0-based indexing.
  Array does not change during processing.

Output:
  q longs, each equal to the corresponding query result.
  Preserve the original input query order.

Numeric contract:
  Every range sum must fit within the long domain.
  If this cannot be guaranteed, use BigInteger or
  another arithmetic model.

Edge cases:
  n=0 is valid only when q=0.
  Out-of-bounds queries must be rejected.
~~~

### Key Details to Lock Down

- **Inclusive or half-open?** `[L,R]` includes R; `[L,R)` excludes R. Formulas and validity checks differ.
- **0-based or 1-based?** The same pair of integers can denote different slices.
- **Static or with updates?** Static prefix sums do not natively support fast updates.
- **SET or ADD?** Replacing a value differs from adding a delta.
- **Must output preserve input query order?** If processing offline or in parallel, preserve query IDs.
- **Which numeric type?** Sums of `int`s can overflow; this example uses `long` and requires sums to fit in `long`.

If two programs do not share these conditions, timing comparisons between them are meaningless.

## 3. Same Contract, Multiple Strategies

For a static array and `SUM(L,R)` queries, there are three natural candidates:

| Solution | Idea | Preprocessing | Per query |
| --- | --- | --- | --- |
| Brute force | Sum each element in the range | O(1) | O(R−L+1), worst O(n) |
| Prefix sums | Store prefix totals | O(n) | O(1) |
| Fenwick Tree | Store bit-aligned block sums | O(n) with linear build | O(log n) |

All three return the exact same q sums in query order. They differ in data organization and cost trade-offs.

### Brute Force Is Not Always a "Bad" Solution

If q is tiny or queried ranges are very short, direct scanning can be fast enough and trivial to audit. It needs no O(n) auxiliary structure. When q is large and many ranges are long, total elements scanned explodes.

### Prefix Sums Fit Static Workloads

You pay O(n) upfront to build the `prefix` array. Thereafter each query performs two lookups and one subtraction. When input is static and queries are plentiful, this is usually simplest and fastest.

### Fenwick Tree Adds Update Capability

Fenwick answers range sums as the difference of two prefix sums, each taking O(log n). It supports O(log n) point additions, making it suitable if future workloads add point updates. Under the current static contract, that update ability goes unused while queries remain asymptotically slower than prefix sums.

## 4. Solution 1: Direct Range Scan

For each query `[L,R]`, loop from L to R and sum:

~~~text
sum = 0
for i = L..R:
    sum += a[i]
answer = sum
~~~

### Complexity

One query costs O(R−L+1). Across q queries, the exact cost in range lengths is:

~~~text
O(sum over queries (R-L+1))
~~~

Worst case is O(nq), when queries span most of the array. Auxiliary space is O(1) beyond the O(q) output array.

### When Does Brute Force Make Sense?

- q is small.
- Queried ranges are very short.
- n is small and a clear baseline is needed.
- Used as an oracle to verify optimized solutions on small inputs.
- Preprocessing cost is not amortized by actual query count.

### When Does It Fail?

If both n and q are large—e.g., 200,000 queries each spanning most of the array—element reads can reach tens of billions. Logical correctness does not mean meeting time limits.

Brute force remains an important baseline: easy to prove, easy to debug, and great for differential testing. Do not discard it from tests just because it is not the optimal production algorithm.

## 5. Solution 2: Prefix Sums

Define:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + a[i]

SUM(L,R) = prefix[R+1] - prefix[L]
~~~

`prefix[k]` is the sum of the first k elements, i.e., `a[0]` through `a[k−1]`.

### Example

~~~text
a      = [5, -2, 7, 1, 0, 4]
prefix = [0, 5, 3, 10, 11, 11, 15]

SUM(1,4)
= a[1]+a[2]+a[3]+a[4]
= -2+7+1+0
= 6

= prefix[5]-prefix[1]
= 11-5
= 6
~~~

### Why Is the Formula Correct?

`prefix[R+1]` holds the sum from `a[0]` to `a[R]`. `prefix[L]` holds the sum from `a[0]` to `a[L−1]`. Subtracting the shared prefix leaves exactly elements L through R.

### Complexity

- Build: O(n) time.
- Per query: O(1).
- Total: O(n+q).
- Auxiliary space: O(n) for prefix, plus O(q) for output.

### Arithmetic Note

If prefix totals exceed `long`, addition or subtraction can overflow and return wrong answers. Use `long` only when constraints prove every prefix and range sum fits in `long`. Otherwise consider `BigInteger`, checked arithmetic, or an appropriate representation.

### Updates Change the Choice

When `a[i]` changes, every prefix from i+1 to n may need updating. If updates interleave with queries, a basic prefix array can cost O(n) per update. Then Fenwick or Segment Tree is usually more appropriate.

## 6. Solution 3: Fenwick Tree

A Fenwick Tree (Binary Indexed Tree) represents prefix sums using blocks sized by the lowest set bit of each index.

With 1-based internal indexing:

~~~text
lowbit(i) = i & (-i)
prefixSum(k):
  total = 0
  while k > 0:
      total += tree[k]
      k -= lowbit(k)
  return total
~~~

Inclusive range sum:

~~~text
SUM(L,R) = prefixSum(R+1) - prefixSum(L)
~~~

### Linear O(n) Build

A Fenwick Tree can be built in O(n) without calling O(log n) point-add per element:

~~~text
for i = 1..n:
    tree[i] += a[i-1]
    parent = i + lowbit(i)
    if parent <= n:
        tree[parent] += tree[i]
~~~

Iterating i ascending, `tree[i]` has already received contributions from all smaller child blocks; we propagate its total to `parent`. Each index is processed a constant number of times.

### Complexity

- Linear build: O(n).
- Prefix sum: O(log n).
- Range sum: two prefix sums, still O(log n).
- Point add: O(log n).
- Auxiliary space: O(n), plus O(q) for output.

### Why Include Fenwick in a Static Problem?

It is a candidate fulfilling the exact same output contract, and the right choice if the workload later adds point updates. However, when the contract is strictly static, prefix sums offer O(1) queries and simpler code. Comparisons must reflect the actual workload rather than crediting hypothetical future updates not in the spec.

## 7. Side-by-Side Comparison

| Criterion | Brute force | Prefix sums | Fenwick Tree |
| --- | --- | --- | --- |
| Same input/output contract | Yes | Yes | Yes |
| Build | None | O(n) | O(n) linear |
| Range sum query | O(range length) | O(1) | O(log n) |
| Point update | No structure needed | O(n) basic | O(log n) |
| Auxiliary structure memory | O(1) | O(n) | O(n) |
| Code complexity | Very simple | Simple | More intricate |
| Static, many queries | Can be slow | Usually best fit | Higher query overhead |
| Dynamic point updates | Rescans data | Expensive updates | Suitable |

### Never Compare Complexity by a Single Number

Brute force depends on individual query lengths, not always n. If every query has length 1, it can be excellent.

Prefix sums must build upfront. When q=0, building the entire prefix array is wasted work. A program might build only when enough queries arrive to amortize construction.

Fenwick uses bit operations and index-dependent jumps; O(log n) alone does not predict exact hardware latency. Still, it provides efficient updates when the workload demands them.

## 8. Shared Example for Cross-Checking

Use a single input:

~~~text
a = [5, -2, 7, 1, 0, 4, -3, 8, 2, -6, 9, 3]

queries:
(0,11)
(0,0)
(2,5)
(4,9)
(7,11)
(3,3)
~~~

All queries are inclusive `[L,R]`, 0-based. Expected results:

| ID | Query | Calculation | Result |
| ---: | --- | --- | ---: |
| 0 | (0,11) | Whole array | 28 |
| 1 | (0,0) | 5 | 5 |
| 2 | (2,5) | 7+1+0+4 | 12 |
| 3 | (4,9) | 0+4−3+8+2−6 | 5 |
| 4 | (7,11) | 8+2−6+9+3 | 16 |
| 5 | (3,3) | 1 | 1 |

Since all three algorithms execute the exact same six queries on the same array, output must be:

~~~text
[28, 5, 12, 5, 16, 1]
~~~

If one method differs, check the contract and implementation before concluding the algorithm is unsuitable.

## 9. Comparing Operation Counts Responsibly

The Java program below counts meaningful operations to clarify how each approach works.

On the sample:

- Brute force reads 29 array elements across six queries.
- Prefix build reads 12 input elements; six queries read 12 prefix values (two per query).
- Fenwick build reads 12 input elements; six queries perform 17 tree-node reads in the Fenwick Tree.

~~~text
brute query element reads = 29
prefix build input reads = 12
prefix query prefix reads = 12
fenwick build input reads = 12
fenwick query tree-node reads = 17
~~~

### Counters Do Not Share Equal Cost Units

One read of `a[i]`, one read of `prefix[k]`, and one read of `tree[k]` do not necessarily cost the same on a CPU. These counts illustrate **work structure** and help validate code behavior; they are not benchmarks and must never be summed arbitrarily into a single performance score.

Prefix build and Fenwick build also incur auxiliary writes, additions, memory traffic, and other overheads. To draw timing conclusions, benchmark under controlled conditions.

### Separate Build and Query

If a million queries hit the same array, build cost amortizes over many queries. If only one query runs, preprocessing may not pay off. Compare:

~~~text
totalCost = buildCost + q * queryCost
~~~

For workloads with updates, add `u * updateCost`; never compare query cost in isolation.

## 10. Verify Correctness Before Comparing Speed

Every solution must satisfy the same postconditions:

1. Output has exact length q.
2. `output[i]` equals the exact sum of `a[L_i..R_i]`.
3. Output order matches input query order.
4. Input array is not mutated.
5. Invalid queries are rejected under the same rules.
6. Results do not overflow per the numeric contract.

### Brief Proofs

**Brute force:** loop adds each element from L to R once, summing the exact slice.

**Prefix sums:** difference `prefix[R+1]−prefix[L]` cancels the shared `[0,L)` prefix, leaving `[L,R]`.

**Fenwick:** decomposes prefixes into disjoint blocks; `prefixSum(k)` sums the blocks covering `[0,k)`. Subtracting two prefixes yields `[L,R]`.

### Differential Testing

Run all three solutions on identical inputs and compare every output element. On any discrepancy, brute force on small inputs serves as an easy-to-audit oracle to pinpoint bugs in prefix/Fenwick.

Do not rely on a single sample. Duplicates, negative numbers, empty arrays, single-element slices, full-array slices, and large values must all be tested.

## 11. Java 17: Three Solutions Behind One API

The program below uses one `Query(left,right)` type for all three methods. Each method returns an `Execution` containing `long[] answers` and two domain-specific counters: input reads during build and structure reads during queries.

- `bruteForce` builds nothing; queries read array elements directly.
- `prefixSums` builds the prefix array once; queries read two prefix entries.
- `fenwick` builds the tree in linear time; queries read tree nodes for two prefixes.
- `verifyExhaustive` enumerates every array of length 0..6 over −2..2 and checks every `[L,R]` range.
- `rejectsInvalidRange` confirms all three reject invalid queries.

Save as `CompareRangeSumSolutions.java`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class CompareRangeSumSolutions {

    record Query(int left, int right) {}

    record Execution(
            long[] answers,
            long buildInputReads,
            long queryStructureReads) {}

    record Verification(
            int arraysChecked,
            long queriesChecked) {}

    private static void validate(
            long[] data, List<Query> queries) {
        Objects.requireNonNull(data, "data");
        Objects.requireNonNull(queries, "queries");

        for (Query query : queries) {
            Objects.requireNonNull(query, "query");
            if (query.left() < 0
                    || query.right() < query.left()
                    || query.right() >= data.length) {
                throw new IllegalArgumentException(
                        "query range out of bounds");
            }
        }
    }

    // Candidate 1: direct scan for every inclusive range.
    static Execution bruteForce(
            long[] data, List<Query> queries) {
        validate(data, queries);
        long[] answers = new long[queries.size()];
        long visits = 0L;

        for (int q = 0; q < queries.size(); q++) {
            Query query = queries.get(q);
            long sum = 0L;
            for (int i = query.left();
                    i <= query.right(); i++) {
                sum += data[i];
                visits++;
            }
            answers[q] = sum;
        }
        return new Execution(answers, 0L, visits);
    }

    // Candidate 2: O(n) prefix construction, O(1) per query.
    static Execution prefixSums(
            long[] data, List<Query> queries) {
        validate(data, queries);
        long[] prefix = new long[data.length + 1];
        long buildReads = 0L;

        for (int i = 0; i < data.length; i++) {
            prefix[i + 1] = prefix[i] + data[i];
            buildReads++;
        }

        long[] answers = new long[queries.size()];
        long queryReads = 0L;
        for (int q = 0; q < queries.size(); q++) {
            Query query = queries.get(q);
            answers[q] = prefix[query.right() + 1]
                    - prefix[query.left()];
            queryReads += 2L;
        }
        return new Execution(
                answers, buildReads, queryReads);
    }

    private static final class FenwickTree {
        private final long[] tree;
        private long nodeReads;

        FenwickTree(long[] data) {
            tree = new long[data.length + 1];

            // Linear O(n) construction.
            for (int i = 1; i <= data.length; i++) {
                tree[i] += data[i - 1];
                int parent = i + (i & -i);
                if (parent <= data.length) {
                    tree[parent] += tree[i];
                }
            }
        }

        // Sum of the first count elements: [0,count).
        long prefixSum(int count) {
            long total = 0L;
            for (int i = count; i > 0; i -= i & -i) {
                total += tree[i];
                nodeReads++;
            }
            return total;
        }

        long rangeSum(int left, int right) {
            return prefixSum(right + 1)
                    - prefixSum(left);
        }

        long nodeReads() {
            return nodeReads;
        }
    }

    // Candidate 3: O(n) build, O(log n) per range query.
    static Execution fenwick(
            long[] data, List<Query> queries) {
        validate(data, queries);
        FenwickTree tree = new FenwickTree(data);
        long[] answers = new long[queries.size()];

        for (int q = 0; q < queries.size(); q++) {
            Query query = queries.get(q);
            answers[q] = tree.rangeSum(
                    query.left(), query.right());
        }
        return new Execution(
                answers, data.length, tree.nodeReads());
    }

    private static List<Query> allRanges(int n) {
        List<Query> queries = new ArrayList<>();
        for (int left = 0; left < n; left++) {
            for (int right = left; right < n; right++) {
                queries.add(new Query(left, right));
            }
        }
        return List.copyOf(queries);
    }

    private static Verification verifyExhaustive() {
        int arraysChecked = 0;
        long queriesChecked = 0L;

        // Every array of length 0..6 over {-2,-1,0,1,2}.
        for (int n = 0; n <= 6; n++) {
            int configurations = 1;
            for (int i = 0; i < n; i++) {
                configurations *= 5;
            }

            for (int code = 0; code < configurations; code++) {
                long[] data = new long[n];
                int remaining = code;
                for (int i = 0; i < n; i++) {
                    data[i] = remaining % 5 - 2;
                    remaining /= 5;
                }

                List<Query> queries = allRanges(n);
                Execution brute = bruteForce(data, queries);
                Execution prefix = prefixSums(data, queries);
                Execution bit = fenwick(data, queries);

                if (!Arrays.equals(
                            brute.answers(), prefix.answers())
                        || !Arrays.equals(
                            brute.answers(), bit.answers())) {
                    throw new AssertionError(
                            "candidate answers differ");
                }

                arraysChecked++;
                queriesChecked += queries.size();
            }
        }
        return new Verification(
                arraysChecked, queriesChecked);
    }

    private static boolean rejectsInvalidRange() {
        long[] one = {1L};
        List<Query> invalid = List.of(new Query(0, 1));

        try {
            bruteForce(one, invalid);
            return false;
        } catch (IllegalArgumentException expected) {
            // Expected.
        }

        try {
            prefixSums(one, invalid);
            return false;
        } catch (IllegalArgumentException expected) {
            // Expected.
        }

        try {
            fenwick(one, invalid);
            return false;
        } catch (IllegalArgumentException expected) {
            // Expected.
        }
        return true;
    }

    private static boolean supportsEmptyInput() {
        long[] empty = {};
        List<Query> noQueries = List.of();

        Execution brute = bruteForce(empty, noQueries);
        Execution prefix = prefixSums(empty, noQueries);
        Execution bit = fenwick(empty, noQueries);

        return brute.answers().length == 0
                && prefix.answers().length == 0
                && bit.answers().length == 0;
    }

    public static void main(String[] args) {
        long[] data = {
                5, -2, 7, 1, 0, 4,
                -3, 8, 2, -6, 9, 3
        };
        List<Query> queries = List.of(
                new Query(0, 11),
                new Query(0, 0),
                new Query(2, 5),
                new Query(4, 9),
                new Query(7, 11),
                new Query(3, 3)
        );
        long[] original = data.clone();

        Execution brute = bruteForce(data, queries);
        Execution prefix = prefixSums(data, queries);
        Execution bit = fenwick(data, queries);

        boolean same = Arrays.equals(
                brute.answers(), prefix.answers())
                && Arrays.equals(
                brute.answers(), bit.answers());

        System.out.println("input n = " + data.length);
        System.out.println("query count = " + queries.size());
        System.out.println(
                "brute answers = "
                + Arrays.toString(brute.answers()));
        System.out.println(
                "prefix answers = "
                + Arrays.toString(prefix.answers()));
        System.out.println(
                "fenwick answers = "
                + Arrays.toString(bit.answers()));
        System.out.println("all answers equal = " + same);
        System.out.println(
                "input unchanged = "
                + Arrays.equals(original, data));

        System.out.println(
                "brute query element reads = "
                + brute.queryStructureReads());
        System.out.println(
                "prefix build input reads = "
                + prefix.buildInputReads());
        System.out.println(
                "prefix query prefix reads = "
                + prefix.queryStructureReads());
        System.out.println(
                "fenwick build input reads = "
                + bit.buildInputReads());
        System.out.println(
                "fenwick query tree-node reads = "
                + bit.queryStructureReads());

        System.out.println(
                "empty input supported = "
                + supportsEmptyInput());
        System.out.println(
                "invalid range rejected = "
                + rejectsInvalidRange());

        Verification verification = verifyExhaustive();
        System.out.println(
                "exhaustive arrays checked = "
                + verification.arraysChecked());
        System.out.println(
                "exhaustive range queries checked = "
                + verification.queriesChecked());

        if (!same
                || !Arrays.equals(
                        brute.answers(), new long[] {
                                28, 5, 12, 5, 16, 1
                        })
                || !Arrays.equals(original, data)
                || !supportsEmptyInput()
                || !rejectsInvalidRange()
                || verification.arraysChecked() != 19531
                || verification.queriesChecked() != 382080) {
            throw new AssertionError("validation failed");
        }
        System.out.println("all checks passed = true");
    }
}
~~~

## 12. Compile, Run, and Expected Stdout

Compile with Java 17:

~~~bash
javac CompareRangeSumSolutions.java
java CompareRangeSumSolutions
~~~

Exact stdout:

~~~text
input n = 12
query count = 6
brute answers = [28, 5, 12, 5, 16, 1]
prefix answers = [28, 5, 12, 5, 16, 1]
fenwick answers = [28, 5, 12, 5, 16, 1]
all answers equal = true
input unchanged = true
brute query element reads = 29
prefix build input reads = 12
prefix query prefix reads = 12
fenwick build input reads = 12
fenwick query tree-node reads = 17
empty input supported = true
invalid range rejected = true
exhaustive arrays checked = 19531
exhaustive range queries checked = 382080
all checks passed = true
~~~

These counters track reads exactly where the code increments them, making results reproducible and verifiable by hand. They are **not CPU cycle counts**, do not measure cache misses, and do not replace benchmarking.

### Why Does the Exhaustive Test Have These Exact Counts?

The number of arrays of length n over a 5-value alphabet is `5^n`. Summing for n=0..6:

~~~text
1 + 5 + 25 + 125 + 625 + 3125 + 15625
= 19531 arrays
~~~

An array of length n has `n(n+1)/2` non-empty closed ranges. Total queries tested across all arrays:

~~~text
5*1 + 25*3 + 125*6 + 625*10
+ 3125*15 + 15625*21
= 382080 queries
~~~

An empty array has 0 valid queries. For every array, all three methods must return identical result arrays.

## 13. Evaluating Complexity Under Real Workloads

### When q Is Small

With only one query, brute force can be cheaper than an O(n) prefix or Fenwick build. If ranges are short, actual elements read are fewer than n. Choose based on q and query lengths, not n alone.

### When q Is Large and Input Is Static

Prefix sums typically win on cost model: O(n+q), O(1) per query. Build cost is amortized across all queries. It is the strong default for repeated range sums on immutable data.

### When Point Updates Occur

If the contract expands to:

~~~text
ADD(i, delta)
SUM(L,R)
ADD(i, delta)
SUM(L,R)
...
~~~

Fenwick supports O(log n) updates and O(log n) queries. A basic prefix array requires O(n) updates or rebuilding. In dynamic workloads, Fenwick can be the right choice even though single queries are slower than static prefix sums.

### When Multiple Query Types Are Needed

If sums, minimums, maximums, assignments, or range updates are needed, a Segment Tree may fit better. Do not pick Fenwick merely because one operation resembles prefix sums; identify all combine operations and updates required.

### Total Cost

With one build and q queries:

~~~text
brute:
  O(sum of queried range lengths)

prefix:
  O(n + q)

Fenwick:
  O(n + q log n)
~~~

With u point updates:

~~~text
Fenwick:
  O(n + (q+u) log n)  // linear build
~~~

These expressions omit constant factors and hardware effects, yet rule out solutions that cannot meet constraints.

## 14. Fair Benchmarking Between Solutions

A benchmark is meaningful only when candidates receive **the same input, same queries, same semantics, and same runtime environment**.

### Benchmarking Workflow

1. Fix or generate a test dataset; save the seed and generation parameters.
2. Verify all candidates produce identical outputs before timing.
3. Run warm-up iterations so the JVM JIT compiles and stabilizes execution paths.
4. Run multiple iterations; use percentiles or suitable summary statistics rather than a single sample.
5. Hold JVM, heap settings, hardware, code revision, and background load constant.
6. Avoid logging or heavy console output inside timed regions.
7. Consume results (e.g., via Blackhole) so dead-code elimination does not optimize away work.
8. Measure build and query separately when structure reuse matches the workload.
9. Measure memory/allocations when memory is constrained.
10. Document input distribution and query/update ratios.

### Why `System.nanoTime()` Alone Is Not Enough

A simple timing loop helps during learning, yet is noisy due to JIT, GC, OS scheduling, CPU frequency scaling, and cache state. Java Microbenchmark Harness (JMH) manages warm-up, forks, iterations, and result consumption reliably for serious benchmarks.

### Do Not Benchmark Each Solution on Its Own Favorable Input

If brute force gets short ranges while prefix gets long ranges, the comparison is unfair. If one method builds once while another rebuilds per query, state the workload and lifecycle explicitly.

### What to Measure

- Wall-clock latency and throughput.
- Build/initialization time.
- Well-defined operation or access counts.
- Heap allocations, peak memory, GC activity.
- CPU/cache/I/O counters when tooling permits.
- Variance across multiple runs.

Never claim "3× faster" from unit-mismatched counters or a single run.

## 15. Separating Correctness, Performance, and Maintainability

Good engineering evaluates three dimensions independently:

**Correctness:** does the candidate satisfy the contract across all valid inputs? Are there proofs or invariants, edge cases, and an oracle?

**Performance:** do total build + query + update costs meet constraints? Do peak memory and allocations fit limits? Are there practical bottlenecks?

**Maintainability:** is code readable, modifiable, testable, and free of hidden assumptions? Does the API express semantics cleanly? Is implementation complexity justified by the benefit?

An O(log n) solution may not be worth the complexity for q=3 and n=20. An O(nq) solution cannot run when both q and n are large. No choice is good without knowing constraints.

### Decision Matrix for the Example

| Situation | Usually appropriate choice | Reason |
| --- | --- | --- |
| Small n, very small q | Brute force | Short code, no build |
| Large n, large q, no updates | Prefix sums | O(1) query |
| Interleaved point updates and queries | Fenwick | O(log n) update/query |
| Diverse range operations | Segment Tree or specialized structure | Supports broader semantics |
| Oracle for small tests | Brute force | Easy independent cross-check |

These are guidelines under the stated contract; real workloads can shift the choice.

## 16. Common Comparison Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Candidates use different endpoints | Different semantics | Lock down inclusive vs. half-open |
| One returns first match, another returns any match | Different output contracts | Define output explicitly |
| Candidates receive different inputs | Unfair benchmark | Share exact fixtures |
| Comparing only query time | Ignores build cost | Measure total build + query |
| Ignoring update workload | Picks wrong structure | List operations in sequence |
| Comparing O(log n) vs. O(1) ignoring q | Context-free conclusion | Compute total cost |
| Treating a small sample as proof | Misses edge cases | Use tests and proofs |
| Comparing checksums only | Can miss subtle mismatches | Compare every output |
| Using `int` for large sums | Overflow | Prove bounds, use `long` |
| Not checking input mutability | Hidden side effects | Compare before/after snapshots |
| Ignoring query order | Misaligned query IDs | Preserve order/IDs |
| Rebuilding structure per query | Artificial overhead | Clarify lifecycle |
| Treating unit-mismatched counters as benchmarks | Misleading conclusions | Use counters only for diagnostics |
| Drawing conclusions from one run | Environment noise | Warm up and repeat |
| Ignoring GC/allocations | Unexpected runtime | Measure memory |
| Choosing Fenwick for static RMQ | Mismatched operation algebra | Check algebraic properties |
| Choosing prefix when updates are frequent | O(n) updates | Fenwick/Segment Tree |
| Missing brute-force oracle | Hard to find optimization bugs | Differential testing |
| Unspecified overflow semantics | Candidates diverge | Lock numeric contract |
| Forcing one winner for all workloads | Rigid decisions | Tie choice to constraints |

## 17. Practice Exercises

1. Write an input/output contract for range sum queries.
2. Change the contract to half-open `[L,R)` endpoints and update all three solutions.
3. Explain why two contracts with different endpoints cannot be benchmarked directly against each other.
4. Count brute-force visits for three queries of lengths 1, 5, and 10.
5. Compute prefix build cost when q=0.
6. Find the q threshold where prefix sums outperform full-range brute scans in the cost model.
7. Prove the prefix formula for inclusive `[L,R]`.
8. Convert the formula to half-open `[L,R)`.
9. Build a Fenwick Tree via point-add and compare against linear build.
10. Prove linear Fenwick build propagates blocks accurately to parents.
11. Count Fenwick tree nodes read for a prefix query.
12. Why does range sum require two prefix queries?
13. Compare O(nq) against O(n+q) when n=q=100,000.
14. Compare memory of prefix sums and Fenwick Tree.
15. Add point updates to the contract and re-evaluate candidates.
16. Implement `ADD(i,delta)` for Fenwick.
17. Implement `SET` by computing delta from current values.
18. Explain why updating a basic prefix array costs O(n).
19. Extend to range minimum and evaluate prefix minimums.
20. Why does minimum lack prefix subtraction?
21. Choose Segment Tree for point set + range minimum.
22. Write a brute-force oracle for range minimum.
23. Generate arrays with negative values and duplicates.
24. Check when sums can overflow `int`.
25. Prove a bound ensuring sums fit within `long`.
26. Switch to `BigInteger` when the contract requires exact sums beyond `long`.
27. Test empty input and empty query lists.
28. Test queries with L<0, R>=n, and L>R.
29. Verify output order when queries are sorted offline.
30. Add query IDs and restore original output order.
31. Construct a test where two candidates differ due to an off-by-one bug.
32. Use differential testing to catch a Fenwick bug.
33. Compute the number of arrays of length 0..6 over a 5-value alphabet.
34. Verify total tested range queries equals 382,080.
35. Extend exhaustive testing to length 7 and estimate the workload.
36. Build fixed-seed randomized tests.
37. Write a property test checking range sums via prefix difference.
38. Write a property test comparing Fenwick against brute force.
39. Benchmark build and query separately.
40. Design warm-up and multi-iteration JVM benchmarks.
41. List sources of noise when timing with `nanoTime`.
42. Explain the role of JMH.
43. Why must counters with different units never be added?
44. Compare throughput vs. latency across workloads.
45. Measure peak heap and allocations.
46. Choose brute force when q is tiny and justify it.
47. Choose prefix sums when q is large and input is static.
48. Choose Fenwick when point updates occur.
49. Choose Segment Tree when operations are diverse.
50. Write a candidate comparison report covering contract, proof, complexity, tests, and benchmarks.

## 18. Checklist Before Concluding One Solution Is Better

- Do all candidates share the exact same **input/output contract**?
- Are endpoints, index base, duplicates, and ordering consistent?
- Are static/dynamic mode, queries/updates, and operation order explicit?
- Are numeric types and overflow semantics proved?
- Does each candidate run on identical input fixtures and output semantics?
- Is correctness verified via proofs/invariants and an oracle?
- Are edge cases, invalid inputs, and exhaustive/random tests covered?
- Have build, query, and update costs all been accounted for?
- Does total complexity fit n, q, and memory limits?
- Have peak memory and allocations been measured where needed?
- Do benchmarks include warm-up, multiple iterations, and identical environments?
- Are diagnostic counters interpreted in their true units?
- Does the final choice match the real workload?
- Is the code simple enough for others to maintain?

**Conclusion:** Comparing multiple solutions is meaningful only when all of them solve the exact same input–output contract. Lock down semantics and constraints first, then compare correctness, total build/query/update cost, memory, implementation complexity, and fair benchmarks. For static range sums, brute force provides the baseline, prefix sums fit many static queries, and Fenwick helps when point updates arrive. No single winner exists independent of workload; every decision should rest on the real contract and solid test evidence.
