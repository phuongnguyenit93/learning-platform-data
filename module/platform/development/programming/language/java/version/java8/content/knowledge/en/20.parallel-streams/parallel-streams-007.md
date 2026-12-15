# Concurrent Collectors vs. Isolated Accumulators in Parallel Streams (Java 8+)

When using `parallelStream()`, multiple parts of the pipeline can run concurrently. If ending with `collect(...)`, accumulation must avoid **data races** and still produce correct results when data is split into chunks and then merged. In the Java Stream API, there are two important models:

1. **Isolated accumulation:** each processing chunk receives its own accumulation container; when chunks finish, the framework uses `combiner` to merge them. The accumulation container can be an `ArrayList`, `HashMap`, or a **non-thread-safe** mutable object, provided it is isolated per the `Collector` contract.
2. **Concurrent collector:** a collector declares the `CONCURRENT` characteristic because it **can accept concurrent `accumulator` calls on the same result container**. When ordering conditions allow, the framework can use a shared container and insert multiple elements into it in parallel.

**You do not need a concurrent collector to use Parallel Streams safely.** Both approaches have been supported since Java 8 and remain valid in modern Java. Choosing between them depends on ordering requirements, result type, merging cost, and tolerance for thread contention.

## 1. Visualizing the execution flow of both models

### Model A: isolated accumulators then merge

```text
Ordered source: [a, b, c, d, e, f]
                        |
                  parallel stream
                 /       |       \
             [a, b]    [c, d]   [e, f]
                |         |        |
            supplier   supplier  supplier
                |         |        |
         accumulator accumulator accumulator
                |         |        |
              A1        A2       A3
                \         |       /
                    combiner
                        |
                  final result
```

- `supplier` creates **new, independent containers**, not reusing the same `ArrayList` or `HashMap` across all tasks.
- `accumulator` operates on the container assigned by the framework for the current data chunk. Because containers of a **non-concurrent** collector are isolated during accumulation, lock-free mutable state can be used within each container.
- `combiner` merges partial containers into a result equivalent to sequential processing.
- Do not assume there are always three partitions or three `supplier` calls; splitting, merging, and container count depend on the implementation.

Example accumulating a list using a standard collector:

```java
List<Integer> values = IntStream.rangeClosed(1, 6)
    .parallel()
    .boxed()
    .collect(Collectors.toCollection(ArrayList::new));

// IntStream source has encounter order:
// values = [1, 2, 3, 4, 5, 6]
```

`ArrayList` is not thread-safe when multiple threads mutate **a single instance**. The example above is still safe because the standard collector and framework guarantee isolation of each accumulation container and merge results per the ordered stream contract.

### Model B: concurrent reduction

```text
Source: [a, b, c, d, e, f]
             |
       parallel stream
        /     |     \
     task 1 task 2 task 3
        \     |     /
         accumulator
        concurrently on
        one container
        designed concurrent
                |
          final result
```

When conditions permit, tasks can update the same `ConcurrentMap` or thread-safe accumulation container. This can reduce the work of merging many partial maps, but it can also create **contention** if all threads update a few hot keys.

Both diagrams only depict **execution possibilities**, not a requirement that the framework always picks one exact model or a fixed number of containers. Even a `CONCURRENT` collector must still have a valid `combiner` and may be used by the framework in a container-merging fashion.

## 2. Read the `Collector<T,A,R>` contract before optimizing

A collector consists of four functions and characteristics:

| Component | Contract to understand |
| --- | --- |
| `Supplier<A> supplier` | Creates a new accumulation container with valid initial state |
| `BiConsumer<A,T> accumulator` | Folds a source element into the accumulation container |
| `BinaryOperator<A> combiner` | Merges two accumulation containers into one valid result |
| `Function<A,R> finisher` | Transforms the accumulation container into the final result; may be identity |
| `Set<Characteristics> characteristics` | Declares **guaranteed** properties; the framework is entitled to use them for optimization |

Three standard characteristics are supported:

- `Collector.Characteristics.CONCURRENT`: `accumulator` **is safe when called concurrently on the same container**. This is a promise about thread-safety of the entire accumulation operation, not merely saying the container is a `ConcurrentHashMap`.
- `Collector.Characteristics.UNORDERED`: the result **does not guarantee preserving encounter order** of the input. It does not mean keys of every `Map` type are iterated randomly; key order of `ConcurrentSkipListMap` still follows its comparator, yet the collector must not be relied upon to guarantee **input element** order.
- `Collector.Characteristics.IDENTITY_FINISH`: finisher is the identity function; the accumulation container can be returned directly as the result. Do not declare it if `A` must be converted to a different `R`.

For `Stream.collect(collector)` to perform **concurrent reduction** on the same container, the key conditions are:

1. The stream is in **parallel** mode.
2. The collector has characteristic `CONCURRENT`.
3. **The stream has no encounter order** *or* the collector has characteristic `UNORDERED`.

These are the conditions described in the official `java.util.stream` documentation. Calling `parallel()` alone does not satisfy the second condition; a collection named "Concurrent" also does not automatically make a collector `CONCURRENT`.

## 3. Isolated accumulator: the reliable default

`Collectors.toList()`, `toCollection(...)`, and `groupingBy(...)` with corresponding standard collectors generally accumulate into partial results and merge them when running in parallel. Example grouping and summing amounts by region:

```java
Map<String, Integer> totalByRegion = sales.parallelStream()
    .collect(Collectors.groupingBy(
        Sale::region,
        TreeMap::new,
        Collectors.summingInt(Sale::amount)
    ));
```

This snippet assumes the `Sale` class from the program in section 9. `TreeMap` is not a concurrent structure, yet grouping is safe because the `groupingBy` collector is a **non-concurrent** collector and the framework ensures each accumulation container is used separately until merging. The resulting keys are sorted in natural order.

### Why isn't `synchronized` needed on separate containers?

For a non-concurrent collector, `Collector` documentation requires the runtime library to guarantee **serial thread confinement**: partial containers are never touched concurrently by multiple threads' `accumulator`. A fresh `ArrayList` or `HashMap` from the supplier can be updated safely within that scope.

This mechanism is **completely different** from creating one shared external `ArrayList` and calling `parallel().forEach(list::add)`. In that wrong approach, tasks actually mutate **the same non-thread-safe list** without isolation.

### `combiner` must be correct

For the result of splitting a stream into chunks to equal sequential processing, a collector must satisfy:

- **Identity:** merging a result with a new empty container must be equivalent to that result itself.
- **Associativity:** processing `a,b,c` in one pass or splitting into groups and merging must produce equivalent results.
- **Ordering:** if the collector requires encounter order, merging must preserve the order guaranteed by the contract.
- **No external shared state:** containers are newly produced, not sharing a mutable object outside the supplier.

Do not use a non-associative accumulation such as "averaging two averages" **without accompanying element counts** and expect every partition split to yield the same result. Likewise, a combiner that just does `return left;` and ignores `right` will drop data in a parallel stream.

## 4. Built-in concurrent collector: `groupingByConcurrent`

If the problem requires **grouping without needing encounter order** inside each group, consider the standard collector:

```java
ConcurrentMap<String, Long> countByRegion = sales.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Sale::region,
        Collectors.counting()
    ));
```

`Collectors.groupingByConcurrent(...)` creates a collector with **CONCURRENT** and **UNORDERED** characteristics, returning a `ConcurrentMap`. This is often suitable for grouping or counting by key on large datasets when merging many partial maps in `groupingBy` becomes expensive.

**Important notes:**

- Do not rely on the default key iteration order of this `ConcurrentMap`.
- If the downstream collector is `Collectors.toList()`, the `List`s inside the resulting map **are not promised to be thread-safe for the application to mutate concurrently after `collect`**. The Collector and Stream framework manage safety during collection; that does not upgrade every value object into a concurrent collection.
- The order of elements inside a group list **is not guaranteed to follow encounter order** by `groupingByConcurrent`, even when the input is an ordered `List`.
- `groupingByConcurrent` has an overload accepting a `mapFactory` when a specific `ConcurrentMap` type is needed; the factory must still create a new, empty, independent map when invoked.

If map keys genuinely need to be **sorted by comparator** while still needing a concurrent collector, a key-ordered concurrent map can be chosen, for example:

```java
ConcurrentMap<String, Long> sortedKeys = sales.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Sale::region,
        ConcurrentSkipListMap::new,
        Collectors.counting()
    ));
```

Requires `import java.util.concurrent.ConcurrentSkipListMap;`. `ConcurrentSkipListMap` iterates keys in comparison order, yet **this still does not guarantee encounter order of elements within groups**. Sorted structures usually incur extra comparison and node-management cost; use when genuinely required.

## 5. `toConcurrentMap` and safe value updates

If each element produces one key and one value, `Collectors.toConcurrentMap(...)` is a concurrent, unordered collector to collect into a `ConcurrentMap`:

```java
ConcurrentMap<String, Integer> totalByRegion = sales.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Sale::region,
        Sale::amount,
        Integer::sum
    ));
```

`Integer::sum` specifies how to merge when duplicate keys occur. If using the two-argument overload `toConcurrentMap(keyMapper, valueMapper)` and duplicate keys appear, collection fails with `IllegalStateException`; do not rely on overwrites.

For operations like non-overflowing integer sums, `Integer::sum` is associative and commutative, so merge order does not alter the result. For string concatenation or picking "the first value" based on order, **an unordered collector may not meet requirements**. Use `groupingBy` with preserved encounter order or another processing model if order is part of business logic.

If the goal is **counting**, `groupingByConcurrent(classifier, counting())` states the intent clearly. When summing by key, both `groupingByConcurrent(..., summingInt(...))` and `toConcurrentMap(keyMapper, valueMapper, mergeFunction)` can fit; pick whichever gives clearer data types, duplicate-key policy, and business meaning.

### "Using ConcurrentHashMap" is not enough

This example may produce a `ConcurrentHashMap`, yet the chosen collector is still **not concurrent**:

```java
Collector<Sale, ?, ConcurrentHashMap<String, Integer>> c =
    Collectors.groupingBy(
        Sale::region,
        ConcurrentHashMap::new,
        Collectors.summingInt(Sale::amount)
    );

boolean sharedAccumulator =
    c.characteristics().contains(Collector.Characteristics.CONCURRENT);
// false: groupingBy is a non-concurrent collector
```

Conversely, `groupingByConcurrent` **does not mean** elements inside downstream `List`s can be safely mutated from multiple threads after returning the result. Thread-safety evaluation must inspect **all operations**, including values stored inside the map.

## 6. Writing an isolated-accumulator collector with `Collector.of`

You can define a custom collector when accumulation has a specialized structure that standard collectors do not directly satisfy. The example below uses a `long[1]` array as an isolated accumulation container to sum integers; this is an example **explaining the mechanism**, since in real applications `mapToLong(...).sum()` or `Collectors.summingLong(...)` is cleaner:

```java
Collector<Integer, long[], Long> sumCollector = Collector.of(
    () -> new long[1],                       // supplier: new accumulator
    (acc, n) -> acc[0] += n,                 // add element
    (left, right) -> {                       // combiner
        left[0] += right[0];
        return left;
    },
    acc -> acc[0]                            // finisher: long -> Long
);

long result = IntStream.rangeClosed(1, 6)
    .parallel()
    .boxed()
    .collect(sumCollector);
// 21
```

Analysis:

1. Each supplier call creates **a separate array** initialized to 0.
2. `accumulator` mutates `acc[0]`, yet **not** by having all threads mutate one array: this collector **does not declare `CONCURRENT`**, so the framework is responsible for isolating accumulation containers.
3. `combiner` adds two partial sums under associativity; the result matches sequential summation within a non-overflowing range.
4. `finisher` converts the array to `Long`, so `IDENTITY_FINISH` cannot be marked.
5. Do not attach `CONCURRENT` to this collector: a single-element array and `+=` **do not allow safe concurrent updates on the same array**.

With extremely large datasets, `long` can still overflow; avoid claiming every addition on every numeric type is mathematically associative and exact. With `double`/`float`, numeric results can also vary slightly due to rounding order when splitting and merging groups. When exact monetary calculations are needed, design appropriate numeric types and rounding policies.

### If actually writing a `CONCURRENT` collector

A custom concurrent collector must guarantee that **calling accumulator from multiple threads on the exact same container is safe**. In particular, consider:

- `ConcurrentHashMap.compute`, `merge`, or `LongAdder` for atomic/striped updates when used properly; do not use unsynchronized `get` then `put` sequences to simulate increment.
- **Value** objects inside a map must also have a thread-safety strategy if multiple threads mutate them; a concurrent map does not automatically make an `ArrayList` inside it thread-safe.
- `combiner` must still be correct, even if the concurrent path may not need to merge multiple containers in some cases.
- Only declare `UNORDERED` if results do not need encounter order; only declare `IDENTITY_FINISH` when `A` and `R` are truly the same result.
- Do not use `ThreadLocal` or `static` variables as a substitute for a proper supplier: worker thread lifetimes, partition combining, and leftover state across runs easily introduce bugs.

For common statistics or grouping tasks, try `groupingByConcurrent`, `toConcurrentMap`, `counting`, and `summingLong` before designing a custom concurrent accumulator. Standard collectors already encapsulate most tricky constraints of parallel collection.

## 7. Data order directly influences the choice

**Encounter order** is the order of elements defined by the source stream. `List.stream()` and `IntStream.rangeClosed(...)` are ordered sources; `HashSet.stream()` has no guaranteed encounter order. `sorted()` can establish order; `unordered()` lets a pipeline drop that constraint.

| Case | Valid expectation |
| --- | --- |
| `list.parallelStream().collect(toList())` | Standard collector preserves encounter order into output list |
| `list.parallelStream().collect(toCollection(ArrayList::new))` | Collects elements in encounter order of ordered source |
| `list.parallelStream().collect(groupingBy(key, downstream))` | Non-concurrent collector; merges containers, keeps order constraints promised by collector and downstream |
| `list.parallelStream().collect(groupingByConcurrent(key))` | Unordered collector; does not require element order within each group or key order |
| `list.parallelStream().unordered().collect(concurrentCollector)` | Allows dropping encounter order; useful if business logic genuinely needs no order |

Do not confuse **`Map.keySet()` iteration order** with element encounter order; a `ConcurrentSkipListMap` whose keys are sorted by name can still hold each group with unspecified element order.

If preserving element order or "first/last element" from the source is mandatory, do not blindly attach `UNORDERED` or switch to `groupingByConcurrent` just because it ran faster in one random measurement. Use an order-preserving collector, process sequentially when necessary, or define explicit ordering/sort keys.

## 8. Practices that easily create data races

### Wrong: sharing an `ArrayList` outside the pipeline

```java
List<Integer> shared = new ArrayList<>();

// Do not use: multiple threads calling add on the same ArrayList.
// IntStream.range(0, 100_000).parallel().forEach(shared::add);
```

Results can lose elements, have wrong size, or cause logical memory corruption due to concurrent structural writes. `forEach` in a parallel stream also does not guarantee encounter order.

Right approach for collecting a list:

```java
List<Integer> collected = IntStream.range(0, 100_000)
    .parallel()
    .boxed()
    .collect(Collectors.toCollection(ArrayList::new));
```

Each accumulation chunk is managed by the collector and stream framework. There is no need to manually use `Collections.synchronizedList` for this goal. `synchronizedList` can protect certain operations on a shared list, yet creates contention and **does not automatically restore encounter order** across `forEach` calls.

### Wrong: counting with a shared mutable variable

```java
int[] counter = {0};

// Do not use: counter[0]++ is not atomic.
// IntStream.range(0, 100_000).parallel().forEach(n -> counter[0]++);
```

If you only want to count, use `count()`; if you want to sum, use `sum()` or an aggregation collector. There is no need to build a concurrent counter just to compute a simple terminal result.

### Wrong: marking `CONCURRENT` to optimize at all costs

In `Collector.of(...)`, adding `Collector.Characteristics.CONCURRENT` merely because you are using `parallelStream()` **violates the contract** if the accumulator is unsafe when two threads update the same container. Such bugs can stay hidden in small tests and surface under production load. Likewise, do not declare `UNORDERED` for operations whose semantics depend on order (e.g., concatenating strings by appearance).

## 9. Runnable Java 8+ program

The program shows that **both models compute the same data accurately**, and a non-concurrent custom collector still works with `parallel()`.

Create file **`ParallelCollectorModelsDemo.java`**:

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.stream.*;

public class ParallelCollectorModelsDemo {

    static final class Sale {
        private final String region;
        private final int amount;

        Sale(String region, int amount) {
            this.region = region;
            this.amount = amount;
        }

        String region() {
            return region;
        }

        int amount() {
            return amount;
        }
    }

    public static void main(String[] args) {
        List<Sale> sales = Arrays.asList(
                new Sale("north", 10),
                new Sale("south", 5),
                new Sale("north", 30),
                new Sale("east", 8),
                new Sale("south", 7),
                new Sale("east", 12));

        // Model A: isolated Maps accumulate independently then merge.
        Map<String, Integer> independent = sales.parallelStream()
                .collect(Collectors.groupingBy(
                        Sale::region,
                        TreeMap::new,
                        Collectors.summingInt(Sale::amount)));

        // Model B: concurrent, unordered collector.
        ConcurrentMap<String, Integer> concurrent = sales.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        Sale::region,
                        Sale::amount,
                        Integer::sum));

        ConcurrentMap<String, Long> counts = sales.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                        Sale::region,
                        Collectors.counting()));

        // ArrayList remains safe inside a non-concurrent collector.
        List<Integer> ordered = IntStream.rangeClosed(1, 6)
                .parallel()
                .boxed()
                .collect(Collectors.toCollection(ArrayList::new));

        // Non-concurrent custom collector using isolated accumulators.
        Collector<Integer, long[], Long> custom = Collector.of(
                () -> new long[1],
                (acc, n) -> acc[0] += n,
                (left, right) -> {
                    left[0] += right[0];
                    return left;
                },
                acc -> acc[0]);

        long total = IntStream.rangeClosed(1, 6)
                .parallel()
                .boxed()
                .collect(custom);

        // Sort ConcurrentMap when printing so demo output is easy to verify:
        // Do not implicitly assume ConcurrentMap iteration order.
        System.out.println("independent totals: " + independent);
        System.out.println("concurrent totals: " + new TreeMap<>(concurrent));
        System.out.println("concurrent counts: " + new TreeMap<>(counts));
        System.out.println("ordered list: " + ordered);
        System.out.println("independent custom sum: " + total);
    }
}
```

Compile and run with JDK 17+ (code uses only Java 8 APIs):

```bash
javac -encoding UTF-8 ParallelCollectorModelsDemo.java
java ParallelCollectorModelsDemo
```

Standard output:

```text
independent totals: {east=20, north=40, south=12}
concurrent totals: {east=20, north=40, south=12}
concurrent counts: {east=2, north=2, south=2}
ordered list: [1, 2, 3, 4, 5, 6]
independent custom sum: 21
```

Calculations verified independently: `east = 8 + 12 = 20`, `north = 10 + 30 = 40`, `south = 5 + 7 = 12`. `groupingByConcurrent + counting` has two transactions in each region. `IntStream.rangeClosed(1, 6)` is ordered, so `toCollection(ArrayList::new)` returns `[1, 2, 3, 4, 5, 6]`. The custom collector sums 1 through 6 to 21.

**Why print `new TreeMap<>(concurrent)`?** To stabilize display order for the example. `toConcurrentMap` itself does not guarantee key order of the resulting map. Copying into a `TreeMap` happens only after `collect` finishes and does not alter how the collector works.

## 10. Choosing a solution for real programs

| Question | Initial choice |
| --- | --- |
| Need a `List` in encounter order? | `toList()` or `toCollection(ArrayList::new)` (isolated accumulator) |
| Need a `Map` with sorted keys? | `groupingBy(key, TreeMap::new, downstream)` |
| Need to keep first-seen key order in sequential stream? | `groupingBy(key, LinkedHashMap::new, downstream)` |
| Need to count or sum by key, order unimportant? | Try `groupingByConcurrent` or `toConcurrentMap` |
| Each key has multiple elements needing source order? | Prefer `groupingBy` with suitable downstream, verify order constraints |
| Need a custom non-thread-safe mutable accumulator? | Use non-concurrent collector with isolated supplier and valid combiner |
| Want to accumulate into same container from multiple threads? | Only use a truly `CONCURRENT` collector and accept/handle order requirements |
| Only need count, sum, or extrema? | Use standard terminal ops/collectors first: `count`, `sum`, `min`, `max`, `summingLong` |

### Performance: parallel is not always faster

- **Split/merge cost:** non-concurrent collectors may create/merge many containers; `groupingBy` over very many keys can incur high map-merge cost.
- **Hot-key contention:** concurrent collectors can have multiple threads updating the same key; `ConcurrentMap` does not eliminate contention.
- **Size and work:** small sources or light operations like adding a few numbers rarely justify scheduling and synchronization costs.
- **Ordering:** preserving encounter order has cost, yet dropping order must not alter product requirements.
- **Result correctness:** check numeric type overflow; floating-point summation can have minor differences due to rounding order.
- **Measurement:** use representative data, JMH for serious benchmarks, and compare sequential pipelines against parallel alternatives under identical conditions.

Do not assume "concurrent collectors are always faster" or "parallelStream is always faster than stream". Pick the readable, business-correct version first; optimize based on measurements and real datasets.

## 11. Common mistakes

| Mistake | Why it is wrong | Solution |
| --- | --- | --- |
| Thinking `parallelStream()` requires every accumulator to be thread-safe | Non-concurrent collectors have containers isolated by the framework | Use standard collectors or custom ones with isolated supplier and valid combiner |
| Passing `ArrayList::new` to collector and thinking multiple threads call `add` on one list | Framework may create multiple separate lists, not necessarily shared | Understand the accumulation model and do not guess container counts |
| Attaching `CONCURRENT` to a custom collector with `long[]` and `+=` | Addition is not atomic; data race when sharing the same array | Do not attach this flag; or design a truly thread-safe accumulator |
| Changing `groupingBy` to `groupingByConcurrent` while still requiring order in group lists | Concurrent collector is unordered | Keep `groupingBy` or explicitly design ordering mechanism |
| Using `ConcurrentHashMap::new` inside `groupingBy` and thinking the collector is `CONCURRENT` | Container type does not determine characteristics | Choose the right collector and check the contract |
| Using `groupingByConcurrent(..., toList())` then mutating the lists concurrently afterward | ConcurrentMap does not make list values thread-safe | Synchronize or use suitable structures in subsequent steps |
| Using `get` + `put` to update sums in a shared map | Two separate ops do not form an atomic sum update | Use `merge`, `compute`, or standard collectors |
| Using `toConcurrentMap(k,v)` when multiple elements share keys | This overload throws on duplicate keys | Supply a merge function per business logic |
| Relying on `HashMap`/`ConcurrentMap` for stable key iteration | No iteration order guarantee | Sort keys for display, or pick an ordered map contract |
| Skipping a valid `combiner` because `CONCURRENT` is set | Framework may still invoke combiner | Satisfy identity/associativity rules on all execution paths |
| Assuming `CONCURRENT` guarantees the exact same container is always used | Framework is allowed to choose execution strategy | Rely only on result contracts, not execution schedules |
| Sharing mutable `ArrayList` via `parallel().forEach` | Races, lost elements, structural corruption | `collect(toCollection(ArrayList::new))` |
| Using `peek` instead of aggregation | Side effects/optimizer not guaranteed | Use terminal operations or standard collectors |
| Optimizing for small sources without measuring | Parallel overhead can exceed benefit | Compare sequential/parallel with representative benchmarks |

## 12. Knowledge self-check

**Exercise 1.** A `List<Integer>` has one million numbers and you want to store all numbers in an `ArrayList` in source order. Do you need to make `ArrayList` thread-safe before calling `parallelStream().collect(toCollection(ArrayList::new))`?

**Answer:** No. This is a non-concurrent collector accumulating into isolated containers, and the framework handles merging properly. However, measure whether running in parallel actually benefits that simple collection.

**Exercise 2.** You need order counts by region and do not care about region order. Should you try `groupingByConcurrent(Sale::region, counting())`?

**Answer:** You can try it; the API matches the result contract and requires no encounter order. Then benchmark against sequential/parallel `groupingBy`, especially if there are few regions and hot keys exist.

**Exercise 3.** A custom collector has `supplier = () -> new long[1]`, `accumulator = (a,n) -> a[0] += n`, and a combiner adding two arrays. Can this collector run with `parallelStream()` without attaching `CONCURRENT`?

**Answer:** Yes. The Stream framework isolates accumulators of a non-concurrent collector and uses the valid combiner. Do not attach `CONCURRENT` because a `long[1]` array is unsafe if multiple threads update it concurrently.

**Exercise 4.** Both `toConcurrentMap` and `groupingByConcurrent` return concurrent maps. Does that guarantee inner `List`s can safely have `add` called by multiple threads after collection?

**Answer:** No. Thread-safety of each inner value or structure must be evaluated separately, not just the outer map.

**Exercise 5.** Why could replacing `groupingBy` with `groupingByConcurrent` be a wrong change in a report requiring "products in each group in exact order of appearance"?

**Answer:** `groupingByConcurrent` is an `UNORDERED` collector; element order within groups is not guaranteed. Keep a collector with encounter-order constraints or order explicitly by a deterministic key.

### Still-applicable official API documentation

- [`Collector` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html): supplier/accumulator/combiner/finisher, identity, associativity, serial thread confinement.
- [`Collector.Characteristics` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html): `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH`.
- [`Collectors` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): `groupingByConcurrent`, `toConcurrentMap`, and other standard collectors.
- [`Stream` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): `collect` and concurrent reduction conditions.
- [`java.util.stream` — Java SE 26 package documentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html): reduction, concurrency, encounter order, and performance trade-offs.
