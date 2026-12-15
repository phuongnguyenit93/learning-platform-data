# Writing a Verifiable Parallel-Safe Collector in Java

A custom collector is reliable only when its result **does not change depending on how the stream splits data into partitions and combines them back together**. When using `parallelStream()`, Java may create multiple independent accumulators and merge them in different tree shapes. If the `combiner` is wrong, shared mutable state is used, or `Collector.Characteristics` are misdeclared, the result may pass on a sequential stream yet fail in parallel.

This lab builds a collector that aggregates orders by region: counting orders, summing amounts in cents, and finding minimum and maximum values. The collector uses a `HashMap` and per-branch mutable accumulators, then merges them with an associative combine operation. Verification checks:
- Sequential stream results against parallel stream results.
- The custom collector against a reference JDK collector.
- Associativity of the `combiner` across three partitions and two parenthesizations.
- Identity laws when merging an accumulator with an empty accumulator.
- Whether declared characteristics match the implementation.

The examples use **Java 8** syntax and APIs and can be compiled on JDK 8 or later. The lesson uses only current collector APIs and does not rely on deprecated mechanisms.

## 1. What Problem Does `Collector` Solve?

A stream pipeline can end with `collect(...)` to gather elements into a result. `Collector<T, A, R>` describes how to perform that reduction:

- `T`: the input element type.
- `A`: the intermediate accumulator type, typically a mutable container.
- `R`: the final result type returned to the caller.

Examples:
- `Collectors.toList()` gathers elements into a `List`.
- `Collectors.toSet()` gathers elements into a `Set`.
- `Collectors.joining(",")` joins strings.
- `Collectors.groupingBy(...)` groups elements by key.
- `Collectors.summarizingLong(...)` computes count/sum/min/max statistics.
- `Collectors.toMap(...)` builds a `Map` using key/value mappers.

A collector can run in either sequential or parallel streams. The stream framework manages creating accumulators, distributing elements, combining accumulators, and invoking the finisher. **The collector author must define the operations so that every valid split/merge produces an equivalent result.**

## 2. Four Functions of a Collector

A collector consists of four core functions and a set of characteristics:

| Component | Conceptual Type | Role |
| --- | --- | --- |
| `supplier` | `() -> A` | Creates a new empty accumulator |
| `accumulator` | `(A, T) -> void` | Adds one element into an accumulator |
| `combiner` | `(A, A) -> A` | Merges two accumulators that processed different partitions |
| `finisher` | `A -> R` | Transforms the accumulator into the final result |
| `characteristics` | `Set<Characteristic>` | Tells the framework what guarantees the collector provides |

Conceptual example with monetary amounts:
- Supplier creates a bucket with count 0.
- Accumulator takes an order and updates count, sum, min, and max.
- Combiner merges the left and right buckets.
- Finisher creates an immutable result object to return to the caller.

`A` and `R` can differ. In this lesson, `A` is `Map<String, Bucket>`, while `R` is `Map<String, Summary>`. The finisher constructs immutable `Summary` objects and returns an unmodifiable map.

## 3. Why Parallel Streams Need a Correct Combiner

Suppose there are 12 orders. A stream might split them into three parts:

```text
Input: [o1 o2 o3 o4 | o5 o6 o7 o8 | o9 o10 o11 o12]

Partition A -> accumulator A
Partition B -> accumulator B
Partition C -> accumulator C

Combine:
combine(A, B) -> AB
combine(AB, C) -> ABC
                    |
                    v
                 finisher
                    |
                    v
                final result
```

Another runtime might combine `B` with `C` first and then combine with `A`. The number of partitions can also vary by data source, runtime, and execution conditions.

If the combine operation is only valid in one specific order, parallel results will be unstable. Therefore, `combiner` must satisfy **associativity**; `supplier` must create an identity container; and `accumulator` and `combiner` must be compatible.

## 4. Three Key Laws in the Collector Contract

### 4.1. Identity constraint

Given an accumulator `a` that already holds data, combining it with an empty accumulator created by `supplier` must yield a result equivalent to `a`:

```text
combine(a, supplier()) ≡ a
```

The `≡` symbol means equivalence of results after the finisher, not necessarily the same object or memory identity.

For example, in summation: merging with a sum of 0 does not change the result. For a statistics map, merging a populated map with an empty map does not change the statistics.

### 4.2. Associativity constraint

For three accumulators `a`, `b`, `c`, the two groupings of combining must be equivalent:

```text
combine(combine(a, b), c)
        ≡
combine(a, combine(b, c))
```

Non-overflowing integer addition is associative. Subtraction is not associative:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Do not use subtraction directly as a combiner if the result must be independent of partitioning. Likewise, string concatenation in an arbitrary order cannot be marked `UNORDERED`.

### 4.3. Compatibility between accumulator and combiner

Adding an element to an accumulator must be equivalent to creating a new accumulator containing only that element and combining it into the original accumulator:

```text
accumulate(a, item)
        ≡
combine(a, accumulate(supplier(), item))
```

If the accumulator updates count and sum while the combiner forgets to add count, or if the accumulator normalizes keys while the combiner does not, the collector will produce different results between sequential and parallel runs.

### 4.4. Finisher must not alter the meaning

The finisher must transform the intermediate state into the corresponding final result. If the finisher drops a key, rounds numbers differently from the accumulator, or depends on state outside the collector, results will no longer be equivalent.

For a collector declaring `IDENTITY_FINISH`, the finisher must be an identity transform; do not declare that characteristic merely as an optimization if an actual conversion takes place.

## 5. Choosing Verifiable Data

The example uses orders with:
- `region`: region name.
- `amountCents`: monetary amount in cents, type `long`.

Using integer cents keeps addition exact within the range of `long`; avoid `double` for money because floating-point arithmetic has rounding errors. The collector computes per region:
- `count`: number of orders.
- `totalCents`: total amount.
- `minCents`: smallest order amount.
- `maxCents`: largest order amount.

Sample data:

```text
north: 1000
south: 2500
north: -200
south: 500
central: 0
```

Expected results:
- `north`: count 2, total 800, min -200, max 1000.
- `south`: count 2, total 3000, min 500, max 2500.
- `central`: count 1, total 0, min 0, max 0.

Negative numbers are included in the example to ensure the collector does not confuse `min`/`max` with an initial value of 0. In a real system, business validation might forbid negative amounts; the collector still needs well-defined semantics.

## 6. Designing a Per-Branch Mutable Accumulator

A `Bucket` is the accumulator for one region. It does not need to be thread-safe if the collector **does not declare `CONCURRENT`** and each partial result is used exclusively by the framework during parallel reduction.

```java
static final class Bucket {
    long count;
    long totalCents;
    long minCents = Long.MAX_VALUE;
    long maxCents = Long.MIN_VALUE;

    void add(long amount) {
        count = Math.addExact(count, 1L);
        totalCents = Math.addExact(totalCents, amount);
        minCents = Math.min(minCents, amount);
        maxCents = Math.max(maxCents, amount);
    }

    Bucket combine(Bucket other) {
        count = Math.addExact(count, other.count);
        totalCents = Math.addExact(totalCents, other.totalCents);
        minCents = Math.min(minCents, other.minCents);
        maxCents = Math.max(maxCents, other.maxCents);
        return this;
    }
}
```

`Math.addExact` detects overflow instead of silently wrapping `long` values. If the sum exceeds the limit, the operation throws `ArithmeticException`; the application must decide the valid data range and how to handle that error.

`Bucket` does not initialize min/max to 0 because if all amounts were positive, min would wrongly become 0; if all amounts were negative, max would wrongly become 0. Because each bucket is created only when its first order arrives, `minCents` and `maxCents` are updated from real data.

`combine` mutates the left bucket and returns it. This is a valid mutable reduction pattern when accumulators are not shared concurrently and the right-hand container is consumed by the framework during the combine step.

## 7. Supplier: Every Accumulator Must Be a Fresh Object

The supplier must return a new empty container each time it is called:

```java
Supplier<Map<String, Bucket>> supplier = HashMap::new;
```

Do not write:

```java
Map<String, Bucket> shared = new HashMap<>();
Supplier<Map<String, Bucket>> supplier = () -> shared;
```

The wrong snippet returns the same map for multiple partial reductions. In a parallel stream, branches can overwrite or corrupt data, trigger race conditions, or cause the combiner to merge a container with itself.

Practical rule: the supplier creates a new container, never fetching from a static field or shared cache. If using an object pool, ownership and lifecycle must be strictly defined; typical collectors do not need pooling.

## 8. Accumulator: Updating One Element Into the Container

For a map keyed by region:

```java
(map, order) -> map
        .computeIfAbsent(order.getRegion(), key -> new Bucket())
        .add(order.getAmountCents())
```

`computeIfAbsent` creates a bucket when the key is absent, then updates the bucket. This uses Java 8's `Map.computeIfAbsent`.

Do not modify the source list or external variables inside the accumulator lambda. Do not write business logs, send messages, update databases, or increment static variables during `collect`. Streams can execute in varying contexts; collectors should focus on pure data aggregation.

The accumulator needs no synchronization if the collector is not concurrent and the stream framework keeps partial containers isolated. That **does not mean** external variables are safe: side effects on a static `HashMap` still cause race conditions.

## 9. Combiner: Merging Two Partial Results

Given two maps `left` and `right`, merge each region:

```java
(left, right) -> {
    right.forEach((region, bucket) ->
            left.merge(region, bucket, Bucket::combine));
    return left;
}
```

- Region exists only in `right`: insert that bucket into `left`.
- Region exists in both: invoke `Bucket.combine` to sum count/total and compute min/max.
- Return `left` as the combined accumulator.

When a bucket from `right` is placed into `left`, the collector retains no application-managed aliases to it; `right` is a consumed partial container and is no longer used independently. If your design could retain or reuse the right-hand partial container, copy the bucket when transferring ownership.

A common mistake is merging totals while forgetting to merge count/min/max. List every accumulator field and define the combine operation for **all** fields. The combine operation must also handle an empty side if a supplier or partition can produce an empty accumulator.

## 10. Finisher: Transforming Buckets into Immutable Results

The intermediate accumulator is `Map<String, Bucket>`. External callers do not need to see mutable `Bucket`s. The finisher creates immutable `Summary` values:

```java
source -> {
    Map<String, Summary> result = new TreeMap<>();
    source.forEach((region, bucket) ->
            result.put(region, new Summary(
                    bucket.count,
                    bucket.totalCents,
                    bucket.minCents,
                    bucket.maxCents)));
    return Collections.unmodifiableMap(result);
}
```

`TreeMap` keeps key ordering deterministic for display and testing. `Collections.unmodifiableMap` prevents callers from mutating the result structure via the returned reference. `Summary` has `final` fields and no setters.

Do not declare `IDENTITY_FINISH` because `A` and `R` have different types: the accumulator is a map of `Bucket`, while the result is a map of `Summary`. The finisher performs a real transformation.

## 11. Assembling the Collector with `Collector.of`

The `Collector.of` factory lets you specify supplier, accumulator, combiner, finisher, and characteristics:

```java
static Collector<Order, Map<String, Bucket>, Map<String, Summary>>
        byRegion() {
    return Collector.of(
            HashMap::new,
            (map, order) -> map
                    .computeIfAbsent(
                            order.getRegion(), key -> new Bucket())
                    .add(order.getAmountCents()),
            (left, right) -> {
                right.forEach((region, bucket) ->
                        left.merge(region, bucket, Bucket::combine));
                return left;
            },
            source -> {
                Map<String, Summary> result = new TreeMap<>();
                source.forEach((region, bucket) ->
                        result.put(region, new Summary(
                                bucket.count,
                                bucket.totalCents,
                                bucket.minCents,
                                bucket.maxCents)));
                return Collections.unmodifiableMap(result);
            },
            Collector.Characteristics.UNORDERED
    );
}
```

This collector:
- Has `UNORDERED` because the statistical result does not depend on the encounter order of orders; the output map is sorted by region using `TreeMap`.
- **Does not have `CONCURRENT`** because `HashMap` and `Bucket` do not support concurrent accumulation on the same container.
- **Does not have `IDENTITY_FINISH`** because the finisher converts `Bucket` to `Summary`.

Use the four-argument `Collector.of` overload if no characteristics apply; the five-argument overload lets you declare characteristics explicitly. Never add a characteristic just to "make parallel faster"; each characteristic is a semantic and thread-safety contract that the implementation must satisfy.

## 12. What Do `UNORDERED`, `CONCURRENT`, and `IDENTITY_FINISH` Mean?

| Characteristic | Commitment | Declare Only When |
| --- | --- | --- |
| `UNORDERED` | Result does not depend on input encounter order | Collector genuinely does not need to preserve order |
| `CONCURRENT` | Accumulator can be called concurrently on the same result container | Container and all mutated state are thread-safe |
| `IDENTITY_FINISH` | Finisher can be skipped because the accumulator already has the result type | `A` and `R` are compatible and finisher is strictly identity |

`UNORDERED` does not mean the `Map` must have a random iteration order. This example does not depend on order arrival sequence, yet the finisher returns a `TreeMap` so keys remain sorted.

`CONCURRENT` is a stronger guarantee than "the collector works with a parallel stream." A non-concurrent collector still runs in parallel using multiple independent accumulators and a combiner. **You do not need `CONCURRENT` to use `parallelStream().collect(...)`.**

When a collector has `CONCURRENT`, the framework may call the accumulator concurrently on the same container whenever concurrent reduction is permitted (an unordered stream or a collector that is also `UNORDERED`). Plain mutable `HashMap`/`Bucket` do not satisfy this guarantee.

`IDENTITY_FINISH` does not mean the finisher "runs fast"; it means the accumulator result can be used directly as `R` without transformation. If the finisher creates a new map, an unmodifiable wrapper, or a different type like `Summary`, you must not declare it.

## 13. Using a Custom Collector with Sequential and Parallel Streams

Once the `byRegion()` factory exists, usage mirrors built-in collectors:

```java
Map<String, Summary> sequential =
        orders.stream().collect(byRegion());

Map<String, Summary> parallel =
        orders.parallelStream().collect(byRegion());
```

`collect` is a terminal operation. Each time a stream terminal operation runs, the pipeline executes and produces a fresh result. Do not reuse a Stream after a terminal operation.

Do not write an external accumulator and call `forEach` on a parallel stream to mutate a regular `Map`:

```java
Map<String, Long> totals = new HashMap<>();

orders.parallelStream().forEach(order ->
        totals.merge(
                order.getRegion(),
                order.getAmountCents(),
                Long::sum));
```

This snippet has a race condition because multiple worker threads can update the same `HashMap`. Use `collect(byRegion())` so the framework manages partial containers and the combiner. If you truly need shared concurrent accumulation, choose the right concurrent data structure and semantics; do not just swap `HashMap` for `ConcurrentHashMap` and assume every value inside is also thread-safe.

## 14. Complete Runnable Program — VerifiableCollectorDemo

Create the file `VerifiableCollectorDemo.java`. This program is Java 8 compatible, using no `record`, `var`, `List.of`, or `Stream.toList`.

```java
import java.util.*;
import java.util.stream.*;

public class VerifiableCollectorDemo {
    static final class Order {
        private final String region;
        private final long amountCents;

        Order(String region, long amountCents) {
            if (region == null || region.trim().isEmpty()) {
                throw new IllegalArgumentException("region is required");
            }
            this.region = region;
            this.amountCents = amountCents;
        }

        String getRegion() { return region; }
        long getAmountCents() { return amountCents; }
    }

    static final class Summary {
        final long count;
        final long totalCents;
        final long minCents;
        final long maxCents;

        Summary(long count, long totalCents,
                long minCents, long maxCents) {
            this.count = count;
            this.totalCents = totalCents;
            this.minCents = minCents;
            this.maxCents = maxCents;
        }

        @Override
        public boolean equals(Object value) {
            if (!(value instanceof Summary)) return false;
            Summary other = (Summary) value;
            return count == other.count
                    && totalCents == other.totalCents
                    && minCents == other.minCents
                    && maxCents == other.maxCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                    count, totalCents, minCents, maxCents);
        }

        @Override
        public String toString() {
            return "count=" + count
                    + ",totalCents=" + totalCents
                    + ",minCents=" + minCents
                    + ",maxCents=" + maxCents;
        }
    }

    static final class Bucket {
        long count;
        long totalCents;
        long minCents = Long.MAX_VALUE;
        long maxCents = Long.MIN_VALUE;

        void add(long amount) {
            count = Math.addExact(count, 1L);
            totalCents = Math.addExact(totalCents, amount);
            minCents = Math.min(minCents, amount);
            maxCents = Math.max(maxCents, amount);
        }

        Bucket combine(Bucket other) {
            count = Math.addExact(count, other.count);
            totalCents = Math.addExact(
                    totalCents, other.totalCents);
            minCents = Math.min(minCents, other.minCents);
            maxCents = Math.max(maxCents, other.maxCents);
            return this;
        }
    }

    static Collector<Order, Map<String, Bucket>, Map<String, Summary>>
            byRegion() {
        return Collector.of(
                HashMap::new,
                (map, order) -> map
                        .computeIfAbsent(
                                order.getRegion(),
                                key -> new Bucket())
                        .add(order.getAmountCents()),
                (left, right) -> {
                    right.forEach((region, bucket) ->
                            left.merge(
                                    region, bucket, Bucket::combine));
                    return left;
                },
                source -> {
                    Map<String, Summary> result = new TreeMap<>();
                    source.forEach((region, bucket) ->
                            result.put(region, new Summary(
                                    bucket.count,
                                    bucket.totalCents,
                                    bucket.minCents,
                                    bucket.maxCents)));
                    return Collections.unmodifiableMap(result);
                },
                Collector.Characteristics.UNORDERED
        );
    }

    static Map<String, Summary> reference(List<Order> orders) {
        Map<String, LongSummaryStatistics> statistics =
                orders.stream().collect(Collectors.groupingBy(
                        Order::getRegion,
                        TreeMap::new,
                        Collectors.summarizingLong(
                                Order::getAmountCents)));

        Map<String, Summary> result = new TreeMap<>();
        statistics.forEach((region, stats) ->
                result.put(region, new Summary(
                        stats.getCount(), stats.getSum(),
                        stats.getMin(), stats.getMax())));
        return Collections.unmodifiableMap(result);
    }

    static Map<String, Bucket> accumulate(
            List<Order> orders,
            Collector<Order, Map<String, Bucket>, Map<String, Summary>>
                    collector) {
        Map<String, Bucket> container =
                collector.supplier().get();
        for (Order order : orders) {
            collector.accumulator().accept(container, order);
        }
        return container;
    }

    static void check(String name, boolean condition) {
        if (!condition) {
            throw new AssertionError(name);
        }
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) {
        Collector<Order, Map<String, Bucket>, Map<String, Summary>>
                collector = byRegion();

        List<Order> sample = Arrays.asList(
                new Order("north", 1000),
                new Order("south", 2500),
                new Order("north", -200),
                new Order("south", 500),
                new Order("central", 0));

        Map<String, Summary> sequential =
                sample.stream().collect(collector);
        Map<String, Summary> parallel =
                sample.parallelStream().collect(collector);
        Map<String, Summary> oracle = reference(sample);

        check("sample sequential equals parallel",
                sequential.equals(parallel));
        check("sample equals JDK reference collector",
                sequential.equals(oracle));
        System.out.println("sample=" + sequential);

        List<Order> empty = Collections.emptyList();
        check("empty result is empty",
                empty.stream().collect(collector).isEmpty());

        List<Order> generated = new ArrayList<>();
        Random random = new Random(20261106L);
        String[] regions = {"north", "south", "central", "west"};
        for (int i = 0; i < 20000; i++) {
            generated.add(new Order(
                    regions[random.nextInt(regions.length)],
                    random.nextInt(20001) - 10000));
        }

        Map<String, Summary> generatedSequential =
                generated.stream().collect(collector);
        Map<String, Summary> generatedParallel =
                generated.parallelStream().collect(collector);
        Map<String, Summary> generatedOracle =
                reference(generated);

        check("20k sequential equals parallel",
                generatedSequential.equals(generatedParallel));
        check("20k equals JDK reference collector",
                generatedSequential.equals(generatedOracle));

        int first = generated.size() / 3;
        int second = generated.size() * 2 / 3;

        Map<String, Bucket> a1 =
                accumulate(generated.subList(0, first), collector);
        Map<String, Bucket> b1 =
                accumulate(generated.subList(first, second), collector);
        Map<String, Bucket> c1 =
                accumulate(generated.subList(second, generated.size()),
                        collector);

        Map<String, Summary> leftAssociated =
                collector.finisher().apply(
                        collector.combiner().apply(
                                collector.combiner().apply(a1, b1), c1));

        Map<String, Bucket> a2 =
                accumulate(generated.subList(0, first), collector);
        Map<String, Bucket> b2 =
                accumulate(generated.subList(first, second), collector);
        Map<String, Bucket> c2 =
                accumulate(generated.subList(second, generated.size()),
                        collector);

        Map<String, Summary> rightAssociated =
                collector.finisher().apply(
                        collector.combiner().apply(
                                a2, collector.combiner().apply(b2, c2)));

        check("combiner associativity",
                leftAssociated.equals(rightAssociated));

        Map<String, Summary> beforeIdentity =
                generated.stream().collect(collector);
        Map<String, Bucket> nonEmpty =
                accumulate(generated, collector);
        Map<String, Summary> afterIdentity =
                collector.finisher().apply(
                        collector.combiner().apply(
                                nonEmpty, collector.supplier().get()));

        check("right identity",
                beforeIdentity.equals(afterIdentity));

        Map<String, Bucket> leftIdentityContainer =
                collector.combiner().apply(
                        collector.supplier().get(),
                        accumulate(generated, collector));

        check("left identity",
                generatedSequential.equals(
                        collector.finisher().apply(
                                leftIdentityContainer)));

        List<Order> prefix =
                new ArrayList<>(generated.subList(0, 100));
        Order probe = new Order("compat", 123);
        List<Order> withProbe = new ArrayList<>(prefix);
        withProbe.add(probe);

        Map<String, Summary> accumulatedDirect =
                withProbe.stream().collect(collector);

        Map<String, Bucket> prefixContainer =
                accumulate(prefix, collector);
        Map<String, Bucket> probeContainer =
                accumulate(Collections.singletonList(probe), collector);

        Map<String, Summary> accumulatedByCombine =
                collector.finisher().apply(
                        collector.combiner().apply(
                                prefixContainer, probeContainer));

        check("accumulator-combiner compatibility",
                accumulatedDirect.equals(accumulatedByCombine));

        check("supplier creates fresh containers",
                collector.supplier().get()
                        != collector.supplier().get());

        check("collector is not concurrent",
                !collector.characteristics().contains(
                        Collector.Characteristics.CONCURRENT));

        check("collector is unordered",
                collector.characteristics().contains(
                        Collector.Characteristics.UNORDERED));

        check("finisher is not identity",
                !collector.characteristics().contains(
                        Collector.Characteristics.IDENTITY_FINISH));

        System.out.println(
                "characteristics=" + collector.characteristics());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 VerifiableCollectorDemo.java
java VerifiableCollectorDemo
```

## 15. Verified Execution Results

Running the program on JDK 24 outputs:

```text
sample sequential equals parallel=PASS
sample equals JDK reference collector=PASS
sample={central=count=1,totalCents=0,minCents=0,maxCents=0, north=count=2,totalCents=800,minCents=-200,maxCents=1000, south=count=2,totalCents=3000,minCents=500,maxCents=2500}
empty result is empty=PASS
20k sequential equals parallel=PASS
20k equals JDK reference collector=PASS
combiner associativity=PASS
right identity=PASS
left identity=PASS
accumulator-combiner compatibility=PASS
supplier creates fresh containers=PASS
collector is not concurrent=PASS
collector is unordered=PASS
finisher is not identity=PASS
characteristics=[UNORDERED]
```

The test generates 20,000 orders using `Random` with a fixed seed `20261106`. A fixed seed keeps test data reproducible; it must **not** be used as a cryptographic key or nonce source.

## 16. Why Is Comparing Against a Reference Collector Valuable?

Comparing sequential and parallel streams alone is not enough. If both the accumulator and combiner share the same logic bug, both results can still match. For instance, if both forget to update `min`, the parallel/sequential test still passes even though the answer is wrong.

In the program, the `reference` method uses a JDK collector:

```java
Collectors.groupingBy(
        Order::getRegion,
        TreeMap::new,
        Collectors.summarizingLong(Order::getAmountCents))
```

`summarizingLong` returns `LongSummaryStatistics` with count, sum, min, and max. This provides an independent implementation as a reference **oracle**. It uses neither `Bucket` nor our custom collector's combiner.

A strong verification suite typically has multiple layers:
1. Check against hand-calculated answers on a small dataset.
2. Compare against a reference API provided by the JDK.
3. Compare sequential and parallel execution.
4. Verify algebraic laws of the accumulator/combiner.
5. Test empty input, single element, duplicate keys, negative values, boundaries, and overflow.

Do not treat a single comparison as complete proof. Each layer catches a different class of bugs.

## 17. Testing Associativity with Three Partitions

The program splits the 20,000-element dataset into three slices:
- `A`: first slice.
- `B`: middle slice.
- `C`: final slice.

Each slice is accumulated into a fresh container. Then compare:

```java
combine(combine(A, B), C)
combine(A, combine(B, C))
```

Both results pass through the finisher and are compared with `Map.equals`. Using independent containers for each grouping is critical because the combiner mutates the left container. If A/B/C were reused after the first combine, the second test would accidentally receive already-mutated data.

Testing associativity is not just writing a formula on paper. It helps catch common bugs:
- Combiner adds sum but omits count.
- Min/max only updates when only one side has the key.
- Using non-associative operations like subtraction or division.
- Picking the "first" element by partition order while declaring the collector unordered.
- Finisher dropping part of the accumulator.

## 18. Testing Identity and Compatibility

The identity test creates an empty accumulator via the supplier and combines it with a populated accumulator. The result after the finisher must equal the result before combining.

The program checks both directions:
- `combine(nonEmpty, empty)`.
- `combine(empty, nonEmpty)`.

The compatibility test takes a prefix and a separate order:
1. Accumulate all directly using the accumulator.
2. Accumulate the prefix into container A.
3. Accumulate the single order into container B.
4. Combine A and B using the combiner.
5. Compare results after the finisher.

This verifies that the accumulator and combiner describe the same aggregation. If the accumulator handles an element under different rules than the combiner, the test exposes it.

The supplier is also tested by calling it twice and asserting the two containers are distinct object references. If the supplier returns the same instance, parallel reduction no longer has independent accumulators.

## 19. Why Does This Collector Not Declare `CONCURRENT`?

The collector uses:
- `HashMap<String, Bucket>`.
- `Bucket` with mutable `long` fields.
- Unsynchronized `computeIfAbsent`, `merge`, and additions.

These structures are **not safe when multiple threads update a single accumulator concurrently**. Yet the collector still works with parallel streams because it does not declare `CONCURRENT`: the framework creates separate partial containers per branch, each branch updates its own container, and the combiner merges them.

Keep this distinction in mind:

| Case | Containers |
| --- | --- |
| Non-`CONCURRENT` collector + parallel stream | Multiple independent accumulators, then combine |
| `CONCURRENT` collector | Accumulator may receive concurrent updates on the same container when reduction conditions allow |

Do not add `CONCURRENT` to characteristics hoping the stream will run faster. If you declare it, you must prove both the map and its mutable values are thread-safe, and that accumulator semantics allow concurrent invocation.

## 20. When Should You Use `groupingByConcurrent`?

The JDK provides `Collectors.groupingByConcurrent` when concurrent grouping is desired. Simple example:

```java
ConcurrentMap<String, List<Order>> grouped =
        orders.parallelStream().collect(
                Collectors.groupingByConcurrent(
                        Order::getRegion));
```

The method returns a `ConcurrentMap`. This is a built-in choice when the goal is grouping by key without needing to preserve encounter order.

Quick comparison:

| API | Use When |
| --- | --- |
| `groupingBy` | Grouping is needed and a concurrent collector is unnecessary |
| `groupingByConcurrent` | Concurrent grouping is desired and encounter order is not needed |
| `Collector.of` | Custom accumulator/combiner/finisher or specialized result is required |

Do not assume `groupingByConcurrent` is always faster. With few keys, high contention, or heavy downstream work, performance depends on data and runtime. Benchmark with realistic workloads before switching collectors.

If a downstream collector is needed, you can combine `groupingBy` with `summarizingLong` or `mapping` to leverage standard collectors rather than writing one from scratch.

## 21. Built-In Collectors to Check Before Writing Your Own

Java 8 provides many composable collectors:
- `counting`: counts elements.
- `summingInt`, `summingLong`, `summingDouble`: sums values.
- `averagingInt`, `averagingLong`, `averagingDouble`: averages values.
- `summarizingInt`, `summarizingLong`, `summarizingDouble`: count/sum/min/max.
- `groupingBy` and `partitioningBy`: groups data.
- `mapping`: applies a mapper before a downstream collector.
- `filtering` does not exist in Java 8; this API was added later, so do not use it in examples targeting Java 8.
- `collectingAndThen`: applies an additional finisher.
- `joining`: joins strings.

Example of grouping + summary without a custom collector:

```java
Map<String, LongSummaryStatistics> stats =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::getRegion,
                        Collectors.summarizingLong(
                                Order::getAmountCents)));
```

Write a custom collector only when built-in collectors cannot express the required result or performance. A custom collector brings the responsibility of verifying identity, associativity, compatibility, and characteristics.

## 22. `collect` and `reduce` Are Not Arbitrarily Interchangeable

`reduce` fits reductions with an identity and an associative operator, typically producing results via immutable combining operations such as sum/min/max.

`collect` is designed for mutable reduction: supplier creates a container, accumulator updates the container, combiner merges containers, and finisher builds the result.

Do not use a mutable identity with `reduce` like this:

```java
List<String> wrong =
        words.parallelStream().reduce(
                new ArrayList<String>(),
                (list, word) -> {
                    list.add(word);
                    return list;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                });
```

This uses a mutable object as the identity in `reduce`, which violates identity/associativity assumptions and produces incorrect results in parallel. Instead use:

```java
List<String> correct =
        words.parallelStream().collect(
                Collectors.toList());
```

Or write a custom `Collector` if a custom container/result is required. `collect` is the appropriate abstraction for mutable accumulation.

## 23. Preserve Encounter Order or Not?

A collector may declare `UNORDERED` only when the result does not depend on encounter order. For instance, count/sum/min/max statistics by region do not depend on order arrival sequence.

If the result is a list preserving input order, the "first/last element", a string joined in order, or a winning record picked by a tie-breaker depending on encounter order, you cannot blindly declare `UNORDERED`.

Even when the source stream has an encounter order, the `UNORDERED` characteristic states that the collector makes no commitment to preserve it. In the example, `TreeMap` sorts keys alphabetically; that is the **key order of the output**, not the order of input orders.

If a deterministic winner is needed, define an explicit comparator/tie-breaker and use an associative combine operation. Do not let a combiner pick "left wins" if correctness depends on the partition tree.

## 24. Parallel Stream Does Not Automatically Mean Faster

Parallel streams incur costs for splitting the data source into partitions, creating per-branch accumulators, coordinating tasks/threads, and combining partial containers. They can also cause contention or extra allocations.

Easily splittable data sources, sufficiently large datasets, significant per-element work, and cheap combiners are better candidates. For small collections, lightweight pipelines, or expensive combiners, sequential streams can be faster.

Do not call `parallel()` just because the API supports it. Check whether the operation is associative; confirm the source splits well; verify there are no shared side effects; compare sequential/parallel; benchmark on production-like data with warm-up and multiple runs; monitor allocations, CPU, GC, and contention.

Testing correctness and benchmarking performance are two separate activities. A collector that runs correctly in parallel is not guaranteed to be faster.

## 25. Checking Overflow and Data Domains

The example uses `Math.addExact` to avoid silently wrapping when the sum exceeds `Long.MAX_VALUE` or drops below `Long.MIN_VALUE`. For monetary data, suitable choices may be:
- `long` cents if using the smallest unit and the total range is bounded.
- `BigDecimal` if business logic requires different decimal precision/scale.
- Other numeric types depending on the domain and data bounds.

If using `BigDecimal`, define scale/rounding at the business layer and verify that combining preserves semantics. Do not convert to `double` and expect parallel addition to match decimal arithmetic.

Tests should cover sums near numeric limits, negative and zero values, a region with a single record, many records with the same key, empty input, and null/blank regions rejected or handled under an explicit policy. Collectors should define overflow failure behavior explicitly; never let numbers wrap and return plausible-looking wrong totals.

## 26. Common Mistakes When Writing Parallel Collectors

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Supplier returns the same container | Race conditions/mixed partial results | Create a fresh container every time |
| Accumulator has external side effects | Results depend on scheduling | Keep aggregation inside the accumulator |
| Combiner omits a field | Sequential/parallel results differ | Merge every field |
| Combiner is non-associative | Result depends on combine tree | Use associative operations |
| Identity container is not truly empty | Extra data added/merged into result | Supplier must return a neutral state |
| Accumulator and combiner have different logic | Partitioning changes results | Verify compatibility |
| Declaring `CONCURRENT` with `HashMap` | Data races/corruption | Omit it or use a truly concurrent design |
| Declaring `UNORDERED` when first/last is needed | Loses encounter-order semantics | Drop characteristic, define tie-breakers |
| Declaring `IDENTITY_FINISH` when converting | Framework skips finisher improperly | Declare only if finisher is identity |
| Finisher unexpectedly mutates accumulator | Result mutated/corrupted | Build clean result independent of external state |
| Using `reduce` with a mutable container | Violates reduction contract | Use `collect` |
| Testing only one small input | Misses partitioning bugs | Test sample, random, and multiple partitions |
| Only comparing sequential vs parallel | Same bug can exist in both | Add an independent oracle |
| Testing only output without testing laws | Unclear whether combiner is valid | Test identity, associativity, compatibility |
| Using `double` for monetary sums | Rounding errors | Use cents/`BigDecimal` per domain |

## 27. What Cases Should a Test Suite Cover?

| Test Group | Data | What to Prove |
| --- | --- | --- |
| Empty | No orders | Empty result, no crash |
| Singleton | One order | Count/min/max all come from that element |
| Duplicate key | Multiple orders in same region | Combiner sums across all partitions |
| Negative/zero | Negative values and 0 | Min/max not wrongly initialized |
| Large input | Thousands of elements | Parallel and sequential match |
| Oracle | Independent JDK collector | Not repeating the same bug |
| Partition tree | Three or more partial containers | Associativity |
| Identity | Empty container | Merging empty does not change result |
| Compatibility | Direct accumulate vs accumulate+combine | Accumulator/combiner share semantics |
| Overflow | Sum exceeding `long` bounds | Error detected per policy |
| Invalid key | Null/blank region | Clear input validation |
| Characteristics | Inspect characteristic set | No false guarantees declared |

A small stream may run in parallel mode without generating enough work to expose race conditions. Use larger datasets and test the combiner directly with independent partitions. For concurrent collectors, also test multiple threads updating the same container in line with declared characteristics.

## 28. Debugging When Sequential Passes but Parallel Fails

When tests reveal sequential/parallel divergence, check in order:

1. **Supplier:** does each call create a fresh accumulator?
2. **Accumulator:** does it update every field without mutating external state?
3. **Combiner:** does it merge every field, including keys present on only one side?
4. **Associativity:** does the result change under different groupings?
5. **Identity:** does merging with an empty container preserve the result?
6. **Compatibility:** is accumulating one element equivalent to combining with a one-element container?
7. **Characteristics:** are `UNORDERED`/`CONCURRENT`/`IDENTITY_FINISH` accurate?
8. **Input:** is the source modified while the pipeline runs? Do mappers/keys depend on time or mutable state?
9. **Numeric domain:** do overflow or floating-point rounding cause differences?
10. **Side effects:** is the accumulator writing to a static map/list, database, or external service?

If it only fails in parallel, do not immediately slap `synchronized` on it to mask symptoms. Identify which container is actually shared and whether the collector falsely promises `CONCURRENT`. A non-concurrent collector already supports parallel execution via separate partial containers and a combiner.

## 29. Notes for Using Collectors in Production Applications

- **Define null policy:** e.g., `Order` constructor rejects null/blank regions. If assigning a default key, make that an explicit business rule.
- **Define overflow policy:** e.g., use `Math.addExact` to fail fast; never wrap silently.
- **Keep the source unmutated:** do not modify a collection while a stream reads it.
- **Keep results immutable where possible:** `Summary` uses `final` fields, and the returned map is wrapped unmodifiable.
- **Avoid global state:** collectors should not read clocks, random generators, default locales, or mutable static fields.
- **Keep the combiner cheap:** avoid sorting an entire partition on every combine when direct aggregation works.
- **Define ordering:** if input order is required, do not declare `UNORDERED`.
- **Do not add `CONCURRENT` casually:** mutable `HashMap`/`Bucket` do not support shared concurrent accumulation.
- **Measure performance separately:** correctness tests are not benchmarks.
- **Reuse collector factories:** a factory can return a new collector, never sharing accumulators across `collect` invocations.

If the finisher returns an unmodifiable map, that protects the map's structure; values must also be immutable if callers should not mutate their contents. In the example, `Summary` has `final` fields and no setters.

## 30. Code Review Checklist for Custom Collectors

**Contract**
- Does supplier return a fresh empty container every time?
- Does accumulator update all fields properly?
- Does combiner merge all fields and return a valid container?
- Does finisher transform properly without depending on external state?
- Have identity and associativity been verified?
- Are accumulator and combiner compatible?

**Parallel safety**
- Are there any side effects on variables outside the collector?
- If not `CONCURRENT`, are partial containers independent?
- If `CONCURRENT`, is all container/value state thread-safe?
- Does `UNORDERED` match the result semantics?
- Is `IDENTITY_FINISH` genuinely an identity operation?

**Testing**
- Are empty/singleton/duplicate/negative/zero/boundary cases tested?
- Are sequential and parallel runs compared?
- Is there an independent oracle?
- Is the combiner tested across different partition trees?
- Are identity and compatibility tested?
- Are overflow and invalid inputs tested?

**Runtime**
- Does the source split well and is the dataset large enough?
- Is there a built-in collector alternative like `groupingBy`/`summarizingLong`?
- Has it been benchmarked on production-like workloads?
- Is the result deterministic per the contract?

## 31. Self-Check Questions

**1. What does `Collector<T, A, R>` describe?**  
How to accumulate elements of type `T` through an accumulator `A` into a result `R`.

**2. What is the supplier's job?**  
Create a new empty accumulator for each partial reduction.

**3. What does the accumulator do?**  
Add one element `T` into container `A`.

**4. What does the combiner do?**  
Merge two accumulators that processed separate slices of data.

**5. What does the finisher do?**  
Transform `A` into the final result `R`.

**6. Why must the combiner be associative?**  
Because the runtime may combine partitions in different tree structures.

**7. What does the identity constraint require?**  
Combining an accumulator with an empty accumulator must yield an equivalent result.

**8. What does compatibility verify?**  
Accumulating one element must be equivalent to creating a single-element partial container and combining.

**9. Does a parallel stream require the collector to be `CONCURRENT`?**  
No. Non-concurrent collectors still run in parallel using independent accumulators and a combiner.

**10. When may `CONCURRENT` be declared?**  
When the accumulator can be called concurrently on the same container while remaining correct.

**11. What does `UNORDERED` mean?**  
The result does not depend on the encounter order of input elements.

**12. Does `TreeMap` make a collector ordered?**  
No. It sorts the keys of the output; `UNORDERED` refers to dependence on input order.

**13. When is `IDENTITY_FINISH` declared?**  
When the accumulator can be used directly as the result without a finisher conversion.

**14. Why must the supplier not return a static `HashMap`?**  
Partitions would share the same container, causing race conditions and corrupted data.

**15. Why does the example collector using `HashMap` still work in parallel?**  
Each branch has its own container; the framework merges them using the combiner.

**16. Why compare against a JDK reference collector?**  
Sequential and parallel can both have the same bug; an independent oracle catches shared logic errors.

**17. When is `groupingByConcurrent` used?**  
When concurrent collector grouping is desired and semantics do not require preserving encounter order.

**18. Should you use `reduce` with a mutable `ArrayList` as identity?**  
No; use `collect`, which is designed for mutable reduction.

**19. Is a parallel stream always faster than a sequential stream?**  
No; splitting tasks and combining have overhead, so benchmark first.

**20. Why use `long` cents for money in the example?**  
Avoids binary rounding errors of `double`; `Math.addExact` detects overflow.

## 32. Summary

- `Collector<T, A, R>` defines supplier, accumulator, combiner, finisher, and characteristics.
- **Identity, associativity, and compatibility** are core requirements for correct parallel splitting and merging.
- **Parallel streams do not require `CONCURRENT` collectors**; non-concurrent collectors still use independent partial containers and a combiner.
- Declare **UNORDERED** only when the result does not depend on encounter order; declare **CONCURRENT** only when the accumulator is truly thread-safe; declare **IDENTITY_FINISH** only when no conversion is needed.
- `Collector.of` is the Java 8 factory for building custom collectors.
- Verify from multiple angles: hand-computed small answers, a JDK oracle, sequential/parallel comparison, partition trees, identity, and compatibility.
- Use built-in collectors like `groupingBy`/`summarizingLong` when they meet your needs; write custom collectors only when custom semantics are required.
- Parallel correctness and performance are separate questions; test the laws first, benchmark second.

### Official Documentation

- [Oracle Java SE 8 — Collector](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collector.html): collector contract, identity/associativity, characteristics, and `Collector.of`.
- [Oracle Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collectors.html): built-in collectors, grouping, summarizing, and concurrent grouping.
- [Oracle Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html): `collect`, reduction, and parallel stream semantics.
- [Oracle Java SE 26 — Collector](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html): current API documentation and `Collector` contract.
- [Oracle Java SE 26 — Collectors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): current factory methods and grouping collectors.
- [Oracle Java SE 26 — Stream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): stream operations, reduction, and execution mode.