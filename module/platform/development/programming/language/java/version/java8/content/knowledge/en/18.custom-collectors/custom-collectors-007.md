# Limits when declaring a concurrent collector in Java Stream

A custom `Collector` can work with `parallelStream()` **without** declaring `Collector.Characteristics.CONCURRENT`. The difference with `CONCURRENT` is that the Stream framework **is permitted to invoke the `accumulator` function concurrently on the same accumulation object** if parallelism and ordering conditions are met. Therefore, adding the `CONCURRENT` flag is **a promise about thread safety and result semantics**, not a trick to make an ordinary collector faster.

This lesson focuses on the limits when declaring a concurrent collector under the **Custom Collectors** topic. The APIs `java.util.stream.Collector`, `Collector.of`, `Collector.Characteristics`, `LongAdder`, and `ConcurrentHashMap` covered here remain relevant in modern Java; examples use Java 8 APIs and run on JDK 17+.

## 1. Distinguishing *parallel collection* and *concurrent reduction*

**Parallel collection**: A Stream can split data into multiple branches. With a non-`CONCURRENT` collector, each branch can accumulate into a separate container, and then `combiner` merges the results. For example, `Collectors.toList()` is commonly used safely with `parallelStream()` even though `ArrayList` internally is not thread-safe: the framework executes according to the collector contract and manages independent containers.

**Concurrent reduction**: Multiple tasks can accumulate into **the same container** if the collector declares `CONCURRENT` and ordering conditions allow. In that case, the `accumulator` code must handle concurrent calls safely.

~~~text
Non-CONCURRENT, parallel:
    task 1 → container A ─┐
                          ├── combiner → result
    task 2 → container B ─┘

CONCURRENT, parallel, and no encounter-order constraint:
    task 1 ───┐
              ├── accumulator → shared container → finisher → result
    task 2 ───┘
~~~

These two diagrams are mental models, **not constraints on partitioning details or JVM thread counts**. `CONCURRENT` does not make `stream()` run in parallel automatically; a parallel stream is required. With small amounts of data, the implementation may perform little or no actual parallel execution.

The conditions for the Stream API to perform concurrent reduction require **all three**:

1. The Stream is in parallel mode.
2. The Collector has `Collector.Characteristics.CONCURRENT`.
3. **The Stream is unordered or the Collector has `Collector.Characteristics.UNORDERED`.**

With a `List` source that has an encounter order, a collector declaring only `CONCURRENT` without `UNORDERED` **will not be used by the framework for concurrent reduction on an ordered source**. You may call `stream.unordered()` when requirements genuinely do not need ordering; do not do so merely to force speed.

## 2. The three Characteristics: promises and limits

| Flag | What you promise | What must not be inferred |
| --- | --- | --- |
| `CONCURRENT` | The `accumulator` function may be called from multiple threads **on the same container A** and still produce the right result. | Does not mean every parallel collector needs this flag; nor does it make execution parallel by itself. |
| `UNORDERED` | The result does not have to preserve the **encounter order** of input elements. | Does not mean the container cannot be iterated in a particular order; nor does it mean elements may be dropped or double-counted. |
| `IDENTITY_FINISH` | The `finisher` function is genuinely identity; accumulation type `A` can be safely cast to result type `R`. | Must not be declared if `finisher` converts `LongAdder → Long`, `StringBuilder → String`, or transforms result type/value. |

Example: a collector computing a **sum** can be `CONCURRENT + UNORDERED` because addition does not depend on element order under integer algebra. A collector building a **list preserving encounter order** cannot validly declare `UNORDERED`. A collector summing with `LongAdder` and returning `Long` has a **non-identity finisher**, so it cannot attach `IDENTITY_FINISH`.

A collector with `CONCURRENT` **does not necessarily also have `UNORDERED`**. Having `CONCURRENT` without `UNORDERED` only allows concurrent reduction when **the source is unordered**. Conversely, if the collector itself declares `UNORDERED`, callers must accept results that do not follow encounter order, even when the initial source is a `List`.

## 3. Four components of a custom `Collector<T, A, R>`

~~~java
Collector<T, A, R> collector = Collector.of(
    supplier,
    accumulator,
    combiner,
    finisher,
    Collector.Characteristics.CONCURRENT,
    Collector.Characteristics.UNORDERED
);
~~~

- **`T`**: element type of the stream.
- **`A`**: intermediate accumulation container type, mutable.
- **`R`**: final result type.
- **`supplier()`**: creates a new, empty container whenever the framework requests one. **Do not return a singleton/static mutable object shared across collect calls**.
- **`accumulator(A,T)`**: adds/records one element. When `CONCURRENT` is present, it must be safe when multiple threads call it on the same `A`.
- **`combiner(A,A)`**: combines two accumulated results; must be correct even when an implementation sometimes skips shared accumulation or restructures the pipeline. **Never return a result that discards one branch**.
- **`finisher(A) -> R`**: converts to the final result. When type `A` differs from `R`, do not declare `IDENTITY_FINISH`.

Important point: **`CONCURRENT` only concerns the ability to accumulate on the same `A`**, and does not replace the identity/associativity/compatibility contract of `combiner`. A collector must yield equivalent results when the Stream splits data, merges in any valid manner, and runs sequentially.

### Combiner identity

Let `a` be an accumulated result from some elements, and `empty = supplier.get()`. Merging an empty container must not change the semantic result:

~~~text
combiner(a, empty) ≃ a
~~~

The `≃` sign means **equivalence with respect to the promised result**, not requiring two mutable objects to share the same reference. For a counter, the empty container holds 0. For a set, the empty container is an empty set.

### Associativity and compatibility

Merging groups in different ways must still produce equivalent results:

~~~text
combine(combine(a, b), c) ≃ combine(a, combine(b, c))
~~~

Likewise, separating elements into containers and merging them must mean the same thing as direct accumulation. If a container holds auxiliary fields, `combiner` must merge **all related state completely**, rather than updating one field and forgetting others.

Do not use time- or thread-dependent comparators or merge operations to decide the result of an unordered collector. For floating-point sums, `double` addition can vary in the last bits because floating-point addition is not strictly associative in machine arithmetic; high-precision or reproducibility requirements need an appropriate aggregation method.

## 4. Correct concurrent collector: accumulating with `LongAdder`

`LongAdder` (since Java 8) supports multiple threads adding to a single counter/sum. It is suitable for illustrating a collector with **shared mutable accumulation**:

~~~java
Collector<Integer, LongAdder, Long> sumCollector = Collector.of(
    LongAdder::new,
    (sum, value) -> sum.add(value),
    (left, right) -> {
        left.add(right.sum());
        return left;
    },
    LongAdder::sum,
    Collector.Characteristics.CONCURRENT,
    Collector.Characteristics.UNORDERED
);
~~~

Why is this valid?

1. Each `supplier` call creates a new `LongAdder`, initially `0`.
2. `LongAdder.add(value)` is safe for multiple threads updating the same accumulator.
3. `combiner` adds the values of two accumulators; integer addition has identity 0 and is associative under Java `long` arithmetic.
4. `finisher` reads the `Long` total only after `collect` finishes. While concurrent updates are happening, `LongAdder.sum()` is not an atomic snapshot; **do not read it mid-accumulation and treat it as a final result**.
5. A sum does not depend on encounter order, so `UNORDERED` is accurate.
6. `A = LongAdder` differs from `R = Long`, so **do not attach `IDENTITY_FINISH`**.

If the actual sum exceeds `long` limits, addition can overflow. `LongAdder` solves concurrency for addition, **not arbitrary-precision arithmetic**. When exact totals beyond the long range are needed, use an appropriate type/algorithm.

**When should you not write this yourself?** If you only need an integer sum, `IntStream.sum()`, `LongStream.sum()`, or `reduce(0, Integer::sum)` is shorter, clearer, and already supports parallel reduction properly. A custom concurrent collector is worthwhile only when you have genuinely specialized accumulation logic and have verified its performance.

## 5. Correct concurrent collector: counting by key with `ConcurrentHashMap`

For the task "count occurrences of each label", you can use the container:

~~~text
ConcurrentHashMap<String, LongAdder>
     key: label → independent, thread-safe counter
~~~

`ConcurrentHashMap` allows concurrent key updates/lookups, while `LongAdder` protects increment operations for each individual key.

Accumulator pattern:

~~~java
(map, label) -> map.computeIfAbsent(
    label, key -> new LongAdder()
).increment()
~~~

If two threads see the same key, `computeIfAbsent` guarantees mapping initialization per the `ConcurrentHashMap` contract; threads obtain the key's `LongAdder` and can call `increment` safely. Do not use a split `if (!map.containsKey(key)) map.put(...)` check in concurrent code because of the race between checking and updating.

Combiner pattern when two intermediate maps exist:

~~~java
(left, right) -> {
    right.forEach((key, count) -> left.computeIfAbsent(
        key, ignored -> new LongAdder()
    ).add(count.sum()));
    return left;
}
~~~

The result receives the combined counts from both branches. `finisher` can copy the mutable map into a `TreeMap<String,Long>` to **print keys in deterministic order**, though because it transforms type/object, it must not declare `IDENTITY_FINISH`.

**Important limit:** `ConcurrentHashMap` forbids `null` keys and `null` values. Input data must contain valid labels; for names/dates/IDs that could be null, handle missing data beforehand. In the counting example, only the final result needs deterministic display; preserving label encounter order is unnecessary.

## 6. Complete Java example with deterministic parallel results

Save the following code in **`ConcurrentCollectorRulesDemo.java`**. The code uses Java 8-compatible APIs and runs on JDK 17+.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class ConcurrentCollectorRulesDemo {

    private static Collector<Integer, LongAdder, Long> sumCollector() {
        return Collector.of(
                LongAdder::new,
                (sum, value) -> sum.add(value),
                (left, right) -> {
                    left.add(right.sum());
                    return left;
                },
                LongAdder::sum,
                Collector.Characteristics.CONCURRENT,
                Collector.Characteristics.UNORDERED
        );
    }

    private static Collector<String,
                             ConcurrentHashMap<String, LongAdder>,
                             Map<String, Long>> countingCollector() {
        return Collector.of(
                ConcurrentHashMap::new,
                (map, label) -> map.computeIfAbsent(
                        label, key -> new LongAdder()
                ).increment(),
                (left, right) -> {
                    right.forEach((key, count) ->
                            left.computeIfAbsent(
                                    key, ignored -> new LongAdder()
                            ).add(count.sum()));
                    return left;
                },
                map -> {
                    Map<String, Long> result = new TreeMap<>();
                    map.forEach((key, count) ->
                            result.put(key, count.sum()));
                    return result;
                },
                Collector.Characteristics.CONCURRENT,
                Collector.Characteristics.UNORDERED
        );
    }

    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(2, 3, 5, 7, 11, 13);
        Collector<Integer, LongAdder, Long> sum = sumCollector();

        long sequential = numbers.stream().collect(sum);
        long parallel = numbers.parallelStream().collect(sum);
        long empty = new ArrayList<Integer>().parallelStream()
                .collect(sum);

        System.out.println("sequential = " + sequential);
        System.out.println("parallel = " + parallel);
        System.out.println("empty = " + empty);
        System.out.println("CONCURRENT = " +
                sum.characteristics().contains(
                        Collector.Characteristics.CONCURRENT));
        System.out.println("UNORDERED = " +
                sum.characteristics().contains(
                        Collector.Characteristics.UNORDERED));
        System.out.println("IDENTITY_FINISH = " +
                sum.characteristics().contains(
                        Collector.Characteristics.IDENTITY_FINISH));

        List<String> labels = Arrays.asList(
                "java", "sql", "java", "junit", "sql", "java");
        Map<String, Long> counts = labels.parallelStream()
                .collect(countingCollector());
        System.out.println("counts = " + counts);

        List<Integer> ordered = numbers.parallelStream()
                .collect(Collectors.toList());
        System.out.println("ordered = " + ordered);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ConcurrentCollectorRulesDemo.java
java ConcurrentCollectorRulesDemo
~~~

Output **independent of thread scheduling**:

~~~text
sequential = 41
parallel = 41
empty = 0
CONCURRENT = true
UNORDERED = true
IDENTITY_FINISH = false
counts = {java=3, junit=1, sql=2}
ordered = [2, 3, 5, 7, 11, 13]
~~~

Output explanation:

- `2+3+5+7+11+13 = 41`, independent of addition order for `long` in this range.
- An empty stream returns `0` because `supplier` creates an initially empty `LongAdder`.
- `CONCURRENT` and `UNORDERED` are declared accurately; `IDENTITY_FINISH` is absent because `finisher` converts `LongAdder` to `Long`.
- The labels contain `java` three times, `sql` twice, and `junit` once. `TreeMap` in the finisher makes the **printed key order** deterministic.
- `Collectors.toList()` does not need to be a concurrent collector to run with a parallel stream. With an ordered `List` source, the result preserves encounter order, returning the original list.

**QA note:** This is an example of parallel data collection **that reads the result only after the terminal `collect` completes**. Never call `LongAdder.sum()` inside a concurrently updating task and treat it as the final total.

## 7. Counterexamples: misdeclaring `CONCURRENT` corrupts data

### 7.1. Shared `ArrayList` is unsafe

~~~java
// COUNTEREXAMPLE: do not run in production.
Collector<Integer, List<Integer>, List<Integer>> broken =
    Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        Collector.Characteristics.CONCURRENT,
        Collector.Characteristics.UNORDERED
    );
~~~

The snippet above is **non-standalone illustrative code**; it requires importing `java.util.ArrayList`, `List`, and `Collector`. `ArrayList.add` is not safe for multiple threads calling it concurrently on a single `ArrayList`, so `CONCURRENT` must not be declared. When a parallel stream feeds elements into the same container, elements can be dropped, internal array structure corrupted, or non-deterministic results produced. A few runs that "look right" do not prove a collector is safe.

The fix if you actually want a list **preserving encounter order** is to remove the concurrent/unordered flags and use:

~~~java
List<Integer> safe = numbers.parallelStream()
    .collect(Collectors.toList());
~~~

Or write a collector with contract-compliant supplier/accumulator/combiner **without attaching `CONCURRENT`** so the framework manages independent containers and merges safely. A `Collections.synchronizedList(...)` can protect individual calls on a list, yet it cannot turn concurrent insertion order into encounter order; do not mark `UNORDERED` if the core requirement is preserving order.

### 7.2. `IDENTITY_FINISH` with mismatched types

~~~java
// COUNTEREXAMPLE: A is StringBuilder, R is expected to be String.
Collector<String, StringBuilder, String> invalid =
    Collector.of(
        StringBuilder::new,
        StringBuilder::append,
        (left, right) -> left.append(right),
        StringBuilder::toString,
        Collector.Characteristics.IDENTITY_FINISH
    );
~~~

This snippet may compile due to generic types, yet it **declares the contract falsely**. The framework is allowed to skip the finisher and return the intermediate `StringBuilder` container as if it were a `String`, causing type errors or wrong results. Remove `IDENTITY_FINISH`; the `Collector.of` overload with the `StringBuilder::toString` finisher is precisely where `A -> R` conversion is needed.

Do not declare `IDENTITY_FINISH` to save a processing step if `finisher` is not genuinely an identity function. This flag states a fact about types and semantics, not an arbitrary optimization toggle.

### 7.3. Supplier returning a shared mutable variable

~~~java
// COUNTEREXAMPLE: singleton reused across multiple collect calls.
static final LongAdder SHARED = new LongAdder();
// Wrong supplier: () -> SHARED
~~~

This is an **isolated illustrative snippet**, not a full Java class. With such a supplier, two collections can accumulate onto old results, and independent collection operations can interfere with each other. Use `LongAdder::new` to create a fresh empty container every time; let the Stream manage container lifecycles for a single collect call.

### 7.4. Plain counters and race conditions

~~~java
// COUNTEREXAMPLE: unprotected counter++.
int[] counter = {0};
Collector<Integer, int[], Integer> brokenCount = Collector.of(
    () -> new int[1],
    (array, item) -> array[0]++,
    (left, right) -> {
        left[0] += right[0];
        return left;
    },
    array -> array[0],
    Collector.Characteristics.CONCURRENT,
    Collector.Characteristics.UNORDERED
);
~~~

This is an **illustrative snippet**; the `counter` variable is unused in the collector and merely alludes to the `int[]` counting issue. `array[0]++` is a **non-atomic** read-increment-write sequence; if two threads invoke it concurrently, updates can be lost. Use `LongAdder`, `AtomicInteger`, or proper synchronization, and verify combiner/finisher compatibility.

## 8. Subtle limits: ordering, combiner, downstream

### 8.1. `CONCURRENT` does not automatically fit order-preserving requirements

If you need result `[A, B, C]` in order of appearance from a `List`, you cannot take a `ConcurrentLinkedQueue` or synchronized list, slap `UNORDERED` on it, and still promise to preserve encounter order. Concurrent insertions occur according to thread scheduling, which need not match source order.

For **counting, unordered sets, or sums**, `UNORDERED` is usually reasonable. For **ordered string joining, position-dependent operations, or taking the first element**, you must preserve ordering in the contract or track position metadata and sort the result. Never rely on whichever thread finishes first.

### 8.2. Having a thread-safe outer container is not enough

`ConcurrentHashMap<K, V>` protects map operations, yet if `V` is an `ArrayList`, calling `map.computeIfAbsent(key, ...).add(item)` from multiple threads can still corrupt the list. For counting, use `LongAdder`; for concurrent grouping, use a concurrency-safe inner container or synchronize properly, and confirm that the overall collector remains correct and does not require order.

Built-in collectors like `Collectors.groupingByConcurrent(classifier, downstream)` already handle concurrency appropriately with respect to the downstream collector they receive. **Do not assume every downstream such as `toList()` automatically has `CONCURRENT`.** When writing a custom collector, the author is responsible for guaranteeing that contract.

### 8.3. Combiner must still be valid

Even when concurrent reduction often accumulates into a single container, `combiner` remains part of the contract. A function that only does `return left;` and drops `right` is buggy whenever `right` holds data. Ensure the combiner neither loses nor double-counts elements and works validly across distinct intermediate containers.

Given two independent mutable containers, the combiner may choose to merge the right-hand values into the left-hand container and return left, as in the `LongAdder` or `ConcurrentHashMap` patterns above. If you manually share objects across multiple containers, merging can double-count or trigger unwanted races.

### 8.4. Do not force `CONCURRENT` onto built-in collectors

`Collectors.toList()`, `Collectors.toMap(...)`, and `Collectors.groupingBy(...)` are designed around their own contracts. There is no standard API to "patch the Characteristics set" of an existing collector arbitrarily without verifying supplier/accumulator/combiner/finisher. For a concurrent map, consider `Collectors.toConcurrentMap(...)` or `groupingByConcurrent(...)`, while accepting their unordered and merge rules.

`Collector.of(supplier, accumulator, combiner)` uses the overload **without a separate finisher** and sets `IDENTITY_FINISH` by design because `R = A`. If you need to convert the container to another type, use the overload with a finisher and set flags truthfully. Do not equate `CONCURRENT` with `IDENTITY_FINISH`.

## 9. Limits on speed and scalability

**Concurrent does not automatically mean faster.** Consider these factors:

- **Contention:** multiple threads updating the same key or hot counter can slow execution down. `LongAdder` is typically suited for high-update counters because it reduces contention compared to a global lock, though it adds memory and overhead over sequential addition.
- **Initialization and coordination overhead:** small datasets can run slower in parallel than sequentially due to splitting, task scheduling, and result aggregation.
- **Hashing and key distribution cost:** `ConcurrentHashMap` works well when many keys are fairly evenly distributed; if all elements share a single key, an accumulation bottleneck still exists.
- **Finisher:** if the finisher must sort all keys in a `TreeMap` or copy the result, that post-collection cost remains; the concurrent flag does not make it vanish.
- **Data source / I/O:** parallel streams fit CPU-bound tasks and splittable data; using mappers/accumulators with I/O or external mutable state dependencies can create bottlenecks or hard-to-control behavior.
- **Precision and arithmetic:** accumulating `double` across threads in different orders can change result bits; `long` sums can overflow when exceeding range. Data constraints must be evaluated upfront.
- **Observability:** do not prove thread safety by watching a single run succeed. Measure with realistic workloads, compare sequential/parallel results, and benchmark with JMH when performance matters.

**Signs a concurrent collector will not pay off:** the pipeline has only a few hundred elements, the accumulator operation is very cheap, there are very few keys, there are many stateful/ordered steps, or a global lock is needed to preserve order. In such cases, a non-concurrent collector with a proper combiner is easier to understand and fast enough.

## 10. Mandatory contract tests before declaring `CONCURRENT`

Test at least the scenarios most likely to expose bugs:

1. **Empty stream:** `supplier` creates the proper identity, `finisher` does not throw NPE.
2. **Single element:** accumulator updates properly.
3. **Multiple elements:** `stream()` and `parallelStream()` yield semantically equivalent results.
4. **Repeated runs:** no state leaks across collect invocations; no singleton supplier.
5. **Heavily repeated keys:** test 1 hot key and many distinct keys to expose contention, lost updates, and bad merges.
6. **Ordered/unordered sources:** know whether the collector promises encounter order; use `unordered()` only when business logic permits.
7. **Mutable containers:** test concurrently when `CONCURRENT` is set, ensuring every update to shared `A` is thread-safe, including nested values inside maps.
8. **Combiner:** merge two containers holding distinct data and check for no lost or double-counted items.
9. **Finisher/flags:** if `A` and `R` differ, `IDENTITY_FINISH` must be absent; if the result depends on order, do not declare `UNORDERED`.
10. **Boundary data:** `null`, overflow, duplicate keys, and external mutation of the final result after collect.

For automated checks, compare **logical values** such as sums, occurrence counts, or set contents. Avoid asserting the iteration order of `ConcurrentHashMap` because the API does not guarantee that order. For stress testing, run repeatedly with varied key distributions; one passing run is not sufficient proof.

## 11. Checklist when deciding to attach flags

Before writing `Collector.Characteristics.CONCURRENT`, ask yourself:

- Is `accumulator` genuinely safe if **multiple threads receive the exact same `A`** concurrently?
- Does `supplier` always create a new, empty container not shared across collect calls?
- Does `combiner` preserve all data and satisfy identity and associativity per contract?
- Does the result genuinely **not require encounter order** to justify attaching `UNORDERED`?
- Does `finisher` transform type or value? If so, **do not attach `IDENTITY_FINISH`**.
- Are there mutable values nested inside a concurrent container making operations unsafe?
- Are sequential, parallel, and empty-stream results equivalent?
- Is the data large enough and contention low enough for concurrent reduction to be beneficial?

**Key takeaway:** `CONCURRENT` is a promise permitting the framework to **share accumulator A across multiple threads**, `UNORDERED` is a promise **not to depend on encounter order**, and `IDENTITY_FINISH` is a promise that **the finisher is genuinely identity**. Declare only the flags your collector actually satisfies. When unsure about safety, keep the collector non-concurrent and let the Stream framework manage intermediate containers.

## Official documentation

- [Oracle Java SE 26 — `Collector`, identity/associativity constraints, and `Collector.of`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html)
- [Oracle Java SE 26 — `Collector.Characteristics`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html)
- [Oracle Java SE 26 — `java.util.stream`: Concurrent reduction and ordering](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 26 — `LongAdder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [Oracle Java SE 26 — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)