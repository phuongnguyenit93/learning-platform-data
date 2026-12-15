# Testing multiple splits and merges for a custom Collector (Java 8)

A custom `Collector` can work **correctly with sequential `stream()` yet fail when `parallelStream()` splits data into multiple parts**. The cause usually lies in `combiner`: forgetting to merge one side, double-merging, misusing shared state, or combining in a way that depends on parenthesization. To properly evaluate a `Collector`, you must **actively test multiple data splits and multiple merge trees** rather than running just a single input example.

This lesson belongs to the Java 8 **Custom Collectors** group. All code uses APIs that remain supported today; the centerpiece is a standalone test program, compilable with Java 8, featuring expected results and comparison against a reference algorithm.

## 1. Why can collection results depend on how data is split?

Suppose the original ordered data is:

```text
[4, -2, 7, 4, 0, 9, -2]
```

A collector computing `count`, `sum`, `min`, and `max` must return:

```text
count=7, sum=20, min=-2, max=9
```

It must be correct both when the Stream processes the seven elements sequentially and when the data is split into:

```text
P1 = [ 4, -2 ]
P2 = [ 7,  4, 0 ]
P3 = [ 9, -2 ]
```

Each part gets its own accumulation state, and then the framework may combine those results in different shapes:

```text
Merge tree 1:    combine(combine(P1, P2), P3)

Merge tree 2:    combine(P1, combine(P2, P3))

Sequential form: add(add(add(...), item), item)
```

If the collector is correct, **the final result must be equivalent under the output contract** across all valid splits. For integer statistics in this lesson, the result fields must be strictly equal. For ordered results, it may need to **preserve encounter order**; for unordered results, the equivalence criterion must account for unorderedness.

### The four Collector components to test

| Component | Role | Common bugs |
| --- | --- | --- |
| `supplier()` | Allocates a new accumulation state `A` | Returns a singleton/shared collection, causing cross-writes |
| `accumulator()` | Incorporates an element `T` into state `A` | Drops elements, updates wrong fields, or mutates source data |
| `combiner()` | Merges two `A` states into one `A` state | Drops the right side, double-counts, or violates ordering rules |
| `finisher()` | Converts `A` into result `R` | Returns incomplete state, leaks mutable state, or mishandles empty sets |

The full signature is `Collector<T, A, R>`: `T` is the source element type, `A` is the internal accumulation type, and `R` is the final result type. When `A` differs from `R`, the finisher usually transforms internal state into a safe-to-use result.

## 2. Mandatory correctness properties

### 2.1. Identity: merging with an empty part must not alter the result

If `e = supplier.get()` is an empty container and `a` is an accumulated container, merging `combine(a, e)` must be equivalent to `a` in its final result. A well-designed collector should also handle an empty container on the left when a split produces an empty segment.

For example, with a statistics accumulator, the empty state must act neutrally:

```text
combine(stats([4,-2]), stats([])) → stats([4,-2])
combine(stats([]), stats([4,-2])) → stats([4,-2])
```

The identity value varies by problem: sums use 0, products use 1, sets use an empty set. For `min/max`, when there are no elements yet, record a **truly empty** state; never expose `Integer.MAX_VALUE` as a fake data value in the public result.

### 2.2. Associativity: changing merge tree structure preserves equivalence

For partial results `a, b, c`, verify:

```text
finish(combine(combine(a, b), c))
    is equivalent to
finish(combine(a, combine(b, c)))
```

Because `combiner` often **mutates** one state and returns it, each merge tree in a test must use **fresh, independent containers**. Never reuse a state already mutated by the first tree when testing the second tree.

### 2.3. Accumulator and combiner must be consistent

Accumulating all data directly:

```text
add(a, x)
add(a, y)
```

must be equivalent to:

```text
left  = add(empty(), x)
right = add(empty(), y)
combine(left, right)
```

In other words, sequential accumulation must not differ from accumulating into separate parts and merging. Checking only `combine(a,b) == combine(b,a)` is **not enough**: some reductions are **associative but not commutative**, such as ordered list concatenation.

### 2.4. Define result equivalence before writing tests

- **Sum, count, min/max with non-overflowing integers:** check every field for exact equality.
- **Ordered lists:** compare with `List.equals`; swapping data blocks changes order, which may be the right behavior to catch bugs.
- **Unordered sets:** compare with `Set.equals` rather than `toString()` or iterator order.
- **`Map`:** compare keys and values with `Map.equals`, avoiding assumptions about `HashMap` print order.
- **Floating-point numbers:** addition is not strictly associative mathematically due to rounding. Define an appropriate tolerance or reference calculation; if business logic demands an order-invariant exact sum, choose an appropriate accumulation type or arithmetic rule.

In the test example, `Summary.equals` clearly defines equivalence. This is better than asserting printed string formats, which can change while the underlying data remains correct.

## 3. Designing a Collector with a clear combiner

We pick a task whose correctness is easy to specify: collecting integers into four fields — **count, sum, min, max**. Implementation components:

- `Acc` is the **mutable state**, used during collection.
- `Summary` is the **immutable result** after `finisher`.
- `Acc.add` accumulates one element.
- `Acc.combine` adds count/sum and merges min/max of two parts, returning the left state itself.
- `Acc.finish` converts accumulation state into `Summary`; for an empty source, min and max are `null`, while count/sum are 0.

This is a valid *mutable reduction* pattern whenever the framework supplies a separate container per accumulation pass. `Acc` does not need to be made thread-safe merely because `parallelStream()` is called: this collector does **not** declare `CONCURRENT`, so isolating separate containers is the Stream framework's responsibility. If an application manually shares a single `Acc` across multiple threads, that is a different use case not guaranteed by this collector.

### Factory signature

```java
// Illustrative excerpt from the full runnable class in section 4:
static Collector<Integer, Acc, Summary> collector() {
    return Collector.of(
        Acc::new,      // supplier: new empty state
        Acc::add,      // accumulator: add one integer
        Acc::combine,  // combiner: merge two states
        Acc::finish    // finisher: finalize result
    );
}
```

Do not declare `IDENTITY_FINISH` because `Acc` and `Summary` are two different types and the finisher performs an actual transformation. Do not declare `CONCURRENT` when `Acc` does not support multiple threads mutating **the same object** simultaneously. These characteristics are semantic contracts, not switches to toggle for speed.

## 4. Standalone test program: multiple splits, two merge trees, and parallel execution

The file **`CollectorPartitionTest.java`** below both defines the custom collector and executes a directly runnable test suite.

It checks:

1. **Independent oracle:** computes reference results using a `for` loop without calling the collector under test.
2. **Concrete expected values:** the sample dataset yields `count=7,sum=20,min=-2,max=9`.
3. **All splits into three contiguous segments:** picks cut points `i, j` with `0 <= i <= j <= n`, including empty segments, unsplit input, and cases with only two non-empty segments.
4. **Both merge trees:** `(a+b)+c` and `a+(b+c)`, always allocating fresh accumulators per tree.
5. **Sequential and parallel runs:** compares against the oracle without relying on the scheduler picking specific partition counts or execution orders.
6. **Shuffled data with a fixed seed:** because these statistics are order-independent, results must stay identical.
7. **10,000-element dataset:** exercises real partitioning in parallel Streams.
8. **Collector used as a downstream of `groupingBy`:** verifies combining per-group state cleanly.

```java
import java.util.*;
import java.util.stream.*;

public class CollectorPartitionTest {
    static final class Summary {
        final long count;
        final long sum;
        final Integer min;
        final Integer max;

        Summary(long count, long sum, Integer min, Integer max) {
            this.count = count;
            this.sum = sum;
            this.min = min;
            this.max = max;
        }

        @Override public boolean equals(Object obj) {
            if (!(obj instanceof Summary)) return false;
            Summary other = (Summary) obj;
            return count == other.count
                && sum == other.sum
                && Objects.equals(min, other.min)
                && Objects.equals(max, other.max);
        }

        @Override public int hashCode() {
            return Objects.hash(count, sum, min, max);
        }

        @Override public String toString() {
            return "count=" + count + ",sum=" + sum
                + ",min=" + min + ",max=" + max;
        }
    }

    static final class Acc {
        long count;
        long sum;
        int min = Integer.MAX_VALUE;
        int max = Integer.MIN_VALUE;

        void add(Integer x) {
            int value = Objects.requireNonNull(x, "input");
            count++;
            sum += value;
            min = Math.min(min, value);
            max = Math.max(max, value);
        }

        Acc combine(Acc right) {
            count += right.count;
            sum += right.sum;
            min = Math.min(min, right.min);
            max = Math.max(max, right.max);
            return this;
        }

        Summary finish() {
            return new Summary(count, sum,
                count == 0 ? null : min,
                count == 0 ? null : max);
        }
    }

    static Collector<Integer, Acc, Summary> collector() {
        return Collector.of(Acc::new, Acc::add,
                            Acc::combine, Acc::finish);
    }

    // Accumulates exactly one segment; each call allocates a new state.
    static Acc accumulate(List<Integer> part) {
        Acc a = new Acc();
        part.forEach(a::add);
        return a;
    }

    // Oracle independent of the Collector and combiner under test.
    static Summary reference(List<Integer> values) {
        long count = 0, sum = 0;
        Integer min = null, max = null;
        for (Integer x : values) {
            int v = Objects.requireNonNull(x, "input");
            count++;
            sum += v;
            min = min == null ? v : Math.min(min, v);
            max = max == null ? v : Math.max(max, v);
        }
        return new Summary(count, sum, min, max);
    }

    static void require(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static int testAllThreeWaySplits(List<Integer> values) {
        int n = values.size();
        Summary expected = reference(values);
        require(expected.equals(values.stream().collect(collector())),
                "sequential");

        int checks = 0;
        for (int i = 0; i <= n; i++) {
            for (int j = i; j <= n; j++) {
                List<Integer> a = values.subList(0, i);
                List<Integer> b = values.subList(i, j);
                List<Integer> c = values.subList(j, n);

                // Tree 1: (a + b) + c.
                Summary leftTree = accumulate(a)
                    .combine(accumulate(b))
                    .combine(accumulate(c))
                    .finish();

                // Tree 2: a + (b + c). Use fresh states!
                Summary rightTree = accumulate(a)
                    .combine(accumulate(b).combine(accumulate(c)))
                    .finish();

                require(expected.equals(leftTree),
                        "left tree i=" + i + " j=" + j);
                require(expected.equals(rightTree),
                        "right tree i=" + i + " j=" + j);
                checks++;
            }
        }
        return checks;
    }

    static final class Row {
        final String category;
        final int points;

        Row(String category, int points) {
            this.category = category;
            this.points = points;
        }
    }

    static Map<String, Summary> group(
            List<Row> rows, boolean parallel) {
        Stream<Row> stream = parallel
            ? rows.parallelStream() : rows.stream();

        return stream.collect(Collectors.groupingBy(
            r -> r.category,
            TreeMap::new,
            Collectors.mapping(r -> r.points, collector())));
    }

    public static void main(String[] args) {
        List<Integer> sample =
            Arrays.asList(4, -2, 7, 4, 0, 9, -2);
        Summary expected = new Summary(7, 20, -2, 9);

        require(expected.equals(reference(sample)),
                "independent reference");
        require(expected.equals(sample.stream().collect(collector())),
                "sample golden");

        int splits = 0;
        splits += testAllThreeWaySplits(
            Collections.<Integer>emptyList());
        splits += testAllThreeWaySplits(
            Collections.singletonList(5));
        splits += testAllThreeWaySplits(
            Arrays.asList(4, 4, -1, 0));
        splits += testAllThreeWaySplits(sample);

        // Supplier must not return a shared state.
        Acc freshA = collector().supplier().get();
        Acc freshB = collector().supplier().get();
        require(freshA != freshB,
                "supplier creates independent accumulators");

        // Seeded shuffling to reproduce bugs when needed.
        Random random = new Random(2026L);
        for (int round = 0; round < 30; round++) {
            List<Integer> shuffled = new ArrayList<>(sample);
            Collections.shuffle(shuffled, random);

            require(expected.equals(
                shuffled.stream().collect(collector())),
                "shuffle sequential " + round);
            require(expected.equals(
                shuffled.parallelStream().collect(collector())),
                "shuffle parallel " + round);
        }

        // Test large dataset to exercise multiple actual partitions.
        List<Integer> large = IntStream.range(0, 10000)
            .boxed().collect(Collectors.toList());
        Summary largeExpected =
            new Summary(10000, 49995000, 0, 9999);
        require(largeExpected.equals(reference(large)),
                "large reference");

        for (int round = 0; round < 20; round++) {
            require(largeExpected.equals(
                large.parallelStream().collect(collector())),
                "large parallel " + round);
        }

        // Use the custom collector inside groupingBy.
        List<Row> rows = Arrays.asList(
            new Row("West", 1), new Row("East", 2),
            new Row("West", 3), new Row("East", 5));

        Map<String, Summary> expectedGroups = new TreeMap<>();
        expectedGroups.put("East", new Summary(2, 7, 2, 5));
        expectedGroups.put("West", new Summary(2, 4, 1, 3));

        require(expectedGroups.equals(group(rows, false)),
                "group sequential");
        require(expectedGroups.equals(group(rows, true)),
                "group parallel");

        System.out.println("sample=" + expected);
        System.out.println("splitTrees=" + splits);
        System.out.println("large=" + largeExpected);
        System.out.println("grouped=" + expectedGroups);
        System.out.println("PASS");
    }
}
```

Run with JDK 8 or later:

```bash
javac -encoding UTF-8 CollectorPartitionTest.java
java CollectorPartitionTest
```

If using JDK 9+ and wanting to ensure the code only calls Java 8 APIs, compile with `javac --release 8 -encoding UTF-8 CollectorPartitionTest.java`. Depending on the newer JDK, the compiler may warn that source/target 8 is obsolete; that is a warning about the compilation target mode, not an indication that the APIs in this lesson have been removed.

**Verified stdout:**

```text
sample=count=7,sum=20,min=-2,max=9
splitTrees=55
large=count=10000,sum=49995000,min=0,max=9999
grouped={East=count=2,sum=7,min=2,max=5, West=count=2,sum=4,min=1,max=3}
PASS
```

In this test, any failing assertion throws `AssertionError`, halting the program before `PASS`. Thus observing a single sequential output is not enough; `PASS` here is printed only after all test groups succeed.

## 5. Understanding the 55-split test in depth

Given a list of `n` elements where three contiguous segments may be empty, pick two cut positions `0 <= i <= j <= n`. The number of `(i, j)` pairs is:

\[
\frac{(n+1)(n+2)}{2}
\]

In the program:

| Dataset | n | Three-way splits | Scenarios covered |
| --- | ---: | ---: | --- |
| Empty list | 0 | 1 | Three empty containers; merge identity |
| Single-element list | 1 | 3 | Element in first, middle, or last segment |
| `[4, 4, -1, 0]` | 4 | 15 | Duplicates, negatives, zero, empty segments |
| `[4, -2, 7, 4, 0, 9, -2]` | 7 | 36 | Multiple cut points and both merge trees |
| **Total** | | **55** | Each split is checked with both merge trees |

On each iteration:

1. `a = values.subList(0, i)`, `b = values.subList(i, j)`, `c = values.subList(j, n)`.
2. Create an independent state for each segment using `accumulate(...)`.
3. Compute both `(a+b)+c` and `a+(b+c)`.
4. Call `finish()` to compare the **public result type** `Summary` against the oracle.
5. Report an error including `i`, `j` if either merge tree is wrong.

This actively invokes `combiner` even when the runtime decides **not to call combiner** during a sequential `stream().collect(...)`. That is the core of testing a custom collector.

### Why is an independent oracle needed?

If you write:

```java
// Counterexample: not an independent oracle.
Summary expected = data.stream().collect(collectorUnderTest);
Summary actual = data.parallelStream().collect(collectorUnderTest);
```

both calls can have the same bug and still match. Therefore the test suite uses an independent `for` loop to compute count/sum/min/max, plus a hand-calculated **golden result** for sample data. We verify both accumulation rules and merging.

### Are 55 splits all possible splits?

No. 55 is **all ways to split into three contiguous segments** across the four selected datasets. For four segments, five segments, or multi-branch merge trees, the space is larger. Still, testing identity/associativity across multiple segments and two merge trees is a practical, highly reproducible test. Alongside that, the test runs in parallel on large data and shuffled data to increase coverage of other bugs.

Do not confuse **"tested many execution schedules"** with **"proven all execution schedules"**. If a collector violates shared-state or concurrency laws, proper design review and concurrency testing are needed rather than relying solely on repeated `parallelStream()` calls.

## 6. Counterexperiment: a buggy combiner can pass sequential tests

A classic bug is a combiner that returns only the left side and discards the right side:

```java
(left, right) -> left  // WRONG: loses all right elements.
```

Because sequential pipelines usually accumulate into a single container, the program can output the right answer with `stream().collect(...)`, letting the bug slip past. You can **force calling combiner** on two populated containers to catch it.

Standalone file **`BrokenCombinerDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class BrokenCombinerDemo {
    public static void main(String[] args) {
        Collector<Integer, List<Integer>, List<Integer>> wrong =
            Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> left // LOSES right!
            );

        List<Integer> input = Arrays.asList(1, 2, 3, 4);
        List<Integer> sequential = input.stream().collect(wrong);

        List<Integer> left =
            new ArrayList<>(Arrays.asList(1, 2));
        List<Integer> right =
            new ArrayList<>(Arrays.asList(3, 4));

        List<Integer> manual =
            wrong.combiner().apply(left, right);

        System.out.println("sequential=" + sequential);
        System.out.println("manual=" + manual);
        System.out.println("brokenDetected=" + !manual.equals(input));
    }
}
```

```bash
javac -encoding UTF-8 BrokenCombinerDemo.java
java BrokenCombinerDemo
```

```text
sequential=[1, 2, 3, 4]
manual=[1, 2]
brokenDetected=true
```

This is an **intentionally buggy example**, used to demonstrate how testing catches the defect. A passing `sequential` result does not prove `combiner` is correct. Direct merging reveals that the right side `[3, 4]` disappeared.

Fix it by appending both sides' data and returning the container holding the result:

```java
// Illustrative code: used when left and right are separate List<T> instances.
(left, right) -> {
    left.addAll(right);
    return left;
}
```

For ordered collectors, appending `left` before `right` matters. Reversing the two parts usually breaks encounter order. Associativity of a merge operation does not imply commutativity.

## 7. Designing a comprehensive test matrix

A new collector should have the following test groups, tailored to its real contract:

| Test category | Input / check | Risk caught |
| --- | --- | --- |
| **Empty** | Zero elements | Wrong supplier/finisher, missing min/max handling |
| **Singleton** | One element at different segment positions | Wrong identity, bugs when one segment is empty |
| **Repeated values** | Duplicate elements, duplicate keys | Accidental deduplication or wrong count merging |
| **Negative/zero/boundary** | Negative values, 0, relevant extremes | Wrong identity/sentinel, sign and sum errors |
| **Split all cuts** | Cuts at all `i, j` within small bounds | Dropped segments or missing branch data |
| **Merge tree** | `(a+b)+c` and `a+(b+c)` | Associativity violation |
| **Empty merge both sides** | `combine(a, empty)` and `combine(empty, a)` | Identity violation |
| **Fresh supplier** | Two calls to `supplier.get()` | Shared mutable state |
| **Golden + independent oracle** | Hand-computed / `for`-loop result | Self-confirming tests against a buggy algorithm |
| **Sequential vs parallel** | Same input, same expected output | Bugs hidden when combiner is skipped |
| **Repeated seeded random** | Seeded shuffles, varied data shapes | Bugs appearing only on certain inputs/partitions |
| **Nested/grouping usage** | `groupingBy(..., mapping(..., custom))` | Wrong results when collector is used per group |
| **Order test** | Strictly ordered data where result must keep order | Inverted branch merges, invalid UNORDERED flag |
| **Concurrency contract** | Only when genuinely supporting `CONCURRENT` | Races when multiple threads mutate shared state |
| **Overflow/precision** | Large sums, floating point, extreme values | Precision loss or numeric overflow |

For inputs coming from APIs, CSVs, or databases, add tests for nulls, malformed records, special characters, and mutable sources. Invalid-input handling must be specified clearly in the collector's contract: **discard, throw, or preserve error details**. In this lesson's integer example, `null` is actively rejected via `Objects.requireNonNull`, rather than silently turned into 0.

## 8. Ordering is part of the test contract

The example collector computes count/sum/min/max and is therefore **independent of encounter order**. Hence we can shuffle the list and still require the exact same result.

However, do not apply a "shuffle must yield the same result" test to every collector. Consider a string-joining collector preserving encounter order:

```text
Input:          [An, Binh, Chi]
Correct result: An|Binh|Chi

New input:      [Chi, An, Binh]
Correct result: Chi|An|Binh
```

For ordered results, what must be verified is:

```text
sequential(input X)
    ==
parallel(input X, if contract requires preserving encounter order)
    ==
manualMerge(contiguous segments of X in exact order)
```

Do not assert that **two reordered inputs** produce equal outputs. For unordered `Set`s, use `Set.equals`; for statistical `Map`s, use `Map.equals`. When a collector legitimately declares `UNORDERED`, equivalence does not have to require identical ordering, while still preserving full business content.

When writing a collector to gather `List<T>` in encounter order, a combiner like `left.addAll(right); return left;` preserves earlier-then-later order when the framework passes partitions per contract. Conversely, `right.addAll(left); return right;` can reverse order in ways that running parallel tests a few times might miss.

## 9. Parallel Stream and the three Collector characteristics

The flags in `Collector.Characteristics` must match the actual implementation:

| Characteristic | When valid? | Common mistake |
| --- | --- | --- |
| `CONCURRENT` | Accumulator may be called concurrently on **the same state** safely | Attaching to unsynchronized mutable `ArrayList`/`HashMap` |
| `UNORDERED` | Result has no requirement to preserve encounter order | Declaring on ordered list/string-joining collectors |
| `IDENTITY_FINISH` | Finisher is genuinely identity and may be skipped; type `A` fits `R` | Using when finisher creates a different result object or freezes data |

In `CollectorPartitionTest`, the collector uses mutable state `Acc` and finishes into immutable `Summary`; none of those characteristics are declared. This is the cautious, accurate choice for the educational example. `parallelStream()` can still use a non-`CONCURRENT` collector by accumulating into separate states and merging.

Under the Java Stream contract, **concurrent reduction** is only appropriate when the stream is parallel, the collector has `CONCURRENT`, and either the source does not require ordering or the collector has `UNORDERED`. Merely switching to `parallelStream()` does not mean any accumulator can run concurrently on a single instance.

**Do not use a single `parallelStream()` run as an oracle for associativity.** The runtime's partitioning plan depends on the data source, thread count, and implementation. The test in section 4 invokes the combiner directly with predetermined segments and merge trees, making failures cleanly reproducible. Parallel tests complement this by verifying integration with the Stream framework.

## 10. Avoid three test patterns that give a false sense of security

### 10.1. Testing only sequentially

```java
// Not enough to verify combiner.
Summary result = data.stream().collect(customCollector);
```

If only supplier and accumulator are exercised, a broken combiner stays hidden. Add direct tests on two or three populated accumulators.

### 10.2. Only comparing parallel against sequential of the same collector

```java
// Two execution paths with the same bug can still match.
Summary x = data.stream().collect(customCollector);
Summary y = data.parallelStream().collect(customCollector);
```

Add golden results for small datasets and an independently written oracle such as a `for` loop or another standard aggregation with a known contract.

### 10.3. Reusing the same mutable accumulator across two merge trees

```java
// Flawed test design: a and b may already be mutated.
Acc first = a.combine(b);
Acc second = a.combine(b); // No longer testing on original state!
```

The right way: recreate all containers via supplier/accumulate for each test branch. If internal state must be compared, take independent snapshots; never mutate test data across measurements.

A similar bug arises when parallel test cases share a `Random`, a `Map`, or a mutable container without lifecycle isolation. For deterministic tests, use fixed seeds and separate input copies; when testing concurrency itself, make shared state an explicit, dedicated test scenario.

## 11. Arithmetic tests: practical associativity and numeric type limits

The example uses `long` for `count` and `sum`, and `int` for min/max. For the tested dataset, values stay within safe bounds. This **does not automatically guarantee overflow safety** for every application:

- `long` is also bounded; very large sums can still overflow. When overflow detection is required, consider `Math.addExact` and define how the system reports errors. When unbounded integers beyond long are required, consider `BigInteger`.
- For currency, business-rule accuracy typically requires `BigDecimal` or storing the smallest integer unit with overflow checks.
- For `double`/`float`, due to rounding, addition can yield different results depending on merge order. Do not demand bitwise equality for every floating-point sum and conclude the combiner is broken: define tolerances, summation algorithms, and reproducibility expectations upfront.
- `min`/`max` may use sentinel values in **internal state** as long as a flag or count distinguishes the empty state. Here, `count==0` makes `Summary.min/max` null; therefore actual inputs equal to `Integer.MIN_VALUE` or `Integer.MAX_VALUE` are handled properly.
- If statistics also feed into `groupingBy`, test each key individually rather than checking only the grand total: one group could merge into another while the overall sum still looks right.

A few small datasets with hand-verified (golden) expectations, combined with large sources having known mathematical totals, provide much stronger evidence than random inputs without an oracle.

## 12. How to test a custom Collector inside groupingBy

The example collector can serve as a **downstream** of `groupingBy`:

```java
// Excerpt from section 4's program, requiring Row and collector().
Map<String, Summary> summaries = rows.stream().collect(
    Collectors.groupingBy(
        r -> r.category,
        TreeMap::new,
        Collectors.mapping(r -> r.points, collector())));
```

Here:

1. `groupingBy` determines groups from `category`.
2. `mapping` extracts `points` as the input for the custom collector.
3. For each group, the collector creates and merges its own `Acc`.
4. `TreeMap::new` specifies key ordering in the result; map values are `Summary` instances.

The program verifies both sequential and parallel modes on two concrete groups:

```text
East: [2, 5]  → count=2, sum=7, min=2, max=5
West: [1, 3]  → count=2, sum=4, min=1, max=3
```

When applications have duplicate keys or empty groups, also test a single group, interleaved groups, equal values across multiple groups, groups with negative numbers, and empty sources. Do not assume `groupingBy` synthesizes groups for keys absent from the source. Sanitize `null` keys before grouping per business policy, since `groupingBy` can throw `NullPointerException` if the classifier returns null.

## 13. Expanding tests systematically

For collectors more complex than a small statistics aggregator, you can apply:

**A. Property tests with seeded random data.** Generate valid number lists using `Random(2026L)`, always recording the seed and failing input. Compare results against an independent oracle. Section 4 shuffles a known list; you can add varied lengths and boundary values to increase coverage.

**B. More merge trees.** For four segments A, B, C, D, check:

```text
(((A+B)+C)+D)
((A+B)+(C+D))
(A+(B+(C+D)))
((A+(B+C))+D)
(A+((B+C)+D))
```

These are the five order-preserving parenthesizations of four segments. If the collector requires encounter order, always keep A before B before C before D. For order-independent results like count/sum/min/max statistics, you can also permute segments to test order independence **if** that is genuinely part of the contract.

**C. Mutation test breaking one component.** Swap the combiner with a version that drops the right side as in section 6 and verify that the test suite actually fails. This proves your tests are not merely comparing two outputs produced by the same buggy implementation.

**D. Collector reusability test.** The same `Collector` instance can collect multiple different Streams **provided the supplier allocates fresh state and none of the functions hold external state**. Repeatedly run `data.stream().collect(collector)`, without reusing a terminated Stream object itself.

**E. Separate resource and performance tests.** Once functionally correct, measure time/memory on representative workloads and compare against standard collectors when appropriate. Never interpret combiner call counts on one machine as a JDK guarantee. Benchmarks need JVM warmup, large enough data, and proper measurement methodology; unit tests should focus on asserting correctness.

## 14. Troubleshooting checklist when a collector fails after split/merge

| Symptom | First suspect | How to confirm |
| --- | --- | --- |
| Sequential passes, parallel drops elements | Combiner loses a part | Force calling combiner on two non-empty parts |
| Result larger than expected | Count/sum double-added | Test two small segments, golden result |
| Wrong only when an empty segment appears | Broken empty-state identity | Test `(empty,a)`, `(a,empty)`, and all-empty |
| Result depends on merge tree | Non-associative combiner | Compare `(a+b)+c` vs `a+(b+c)` on fresh states |
| List has reversed order | Combiner merges right before left | Test ordered source and compare Lists |
| Two collect calls affect each other | Supplier returns same mutable instance | Assert two `supplier.get()` calls yield distinct objects |
| Flaky parallel failures | Shared state, race, or broken contract | Audit external state, `CONCURRENT` flag, build repro case |
| Only one group wrong in groupingBy | Misgrouped key or bad per-group merge | Per-key oracle and interleaved-key tests |
| Wrong min/max on empty input | Sentinel leaked as real data | Test `Collections.emptyList()` and extreme values |
| Differing trailing decimals | Floating point not strictly associative | Define desired precision, use tolerance/proper numeric type |

These checks target **the Collector laws**, independent of how a particular JVM splits workloads. When a bug appears, shrink the input to the smallest reproducible set and log the seed, cut points, and merge tree shape to fix the violated condition directly.

## 15. Self-check questions

**1. Why is running `parallelStream().collect(...)` 100 times still insufficient to prove a combiner is correct?**  
Because the runtime is not obligated to exercise every split or every merge tree. Controlled split-and-merge tests plus an independent oracle are needed.

**2. Can the combiner `(left,right)->left` pass sequential tests?**  
Yes. Sequential accumulation may never invoke the combiner; `BrokenCombinerDemo` proves manual merging drops the right side.

**3. Why does each merge-tree test need fresh accumulators?**  
Because the combiner may mutate mutable containers. Reusing state causes the second test to read data already modified by the first.

**4. What requirement must `combine(a, empty)` satisfy?**  
The result must be equivalent to `a` after the finisher. That is the identity constraint under the Collector contract.

**5. Should you require `combine(a,b) == combine(b,a)` for a collector building an ordered list?**  
No. List concatenation is generally not commutative; what must be checked is result equivalence under valid order-preserving splits and merges.

**6. When may `CONCURRENT` be declared?**  
Only when the accumulator works properly under concurrent calls from multiple threads on the same container, and corresponding semantic conditions are guaranteed. Calling `parallelStream()` does not automatically make an unsynchronized accumulator concurrent.

**7. In the test suite, what does 55 represent?**  
The total number of ways to cut four datasets of lengths 0, 1, 4, and 7 into three contiguous segments. Each cut is tested with both merge tree shapes.

**8. Why keep golden results in addition to an oracle?**  
Because an oracle is also code that can have bugs. A small example with hand-verified values validates both independence and correctness of the oracle.

## Official documentation

- [Java SE 8 — Collector](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/Collector.html): supplier, accumulator, combiner, finisher, **identity/associativity constraints**, and characteristics.
- [Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/Stream.html): `collect(Collector)`, `collect(supplier,accumulator,combiner)`, and parallel Streams.
- [Java SE 8 — Stream package](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/package-summary.html): mutable reduction, parallel reduction, side effects, and associativity considerations.
- [Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/Collectors.html): `groupingBy`, `mapping`, and standard collectors for reference.

**Key takeaway:** a custom collector is trustworthy only when it is right across **sequential accumulation**, **merging independent parts**, **changing merge trees**, **empty cases**, and **integration with parallel Streams**. Write an independent oracle, generate multiple cut points, allocate fresh state for every test, and compare results according to the exact contract for type, order, and precision.