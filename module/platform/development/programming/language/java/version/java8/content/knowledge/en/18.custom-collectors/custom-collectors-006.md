# Per-partition accumulators in custom Java Stream Collectors

## Lesson objectives

After this lesson, you will be able to:

1. Explain why a non-concurrent Collector can still be used safely with `parallelStream()`, even when the accumulation container is `ArrayList`, `HashMap`, or a custom mutable object.
2. Distinguish the **input element T**, the **intermediate accumulation container A**, and the **final result R** in `Collector<T, A, R>`.
3. Accurately describe the roles of supplier, accumulator, combiner, and finisher and their relationships when a Stream is split into processing partitions.
4. Understand "a separate accumulator per partition" as the **container-isolation model for non-CONCURRENT collectors**, not a promise that "each thread gets exactly one container".
5. Design `Collector.of(...)` to guarantee correct results on both sequential and parallel streams.
6. Recognize when a collector is actually permitted to accumulate concurrently on the same container (`CONCURRENT`), and the mandatory safety conditions.
7. Avoid mistakes such as suppliers returning shared objects, combiners losing data, side effects, incorrect characteristics flags, and using a mutable identity in `reduce`.

**Version scope:** Collector, Collector.of, Stream.collect, and Collector.Characteristics appeared in Java 8 and remain current Stream APIs. Examples in this lesson use Java 17+ for easy compilation/execution on modern JDKs. The lesson does not rely on legacy APIs or internal implementation details not guaranteed by Java.

## 1. Why are separate accumulators needed when partitioning?

A collection (*mutable reduction*) transforms Stream elements into a result by updating an intermediate structure: adding elements to a List, incrementing a counter, summing numbers, updating a Map, or recording statistics.

With a sequential stream, you can picture a single container being created and receiving each element in turn:

~~~text
Source: [A, B, C, D]
           |
       supplier()
           |
        container
           |
    accumulator(A)
    accumulator(B)
    accumulator(C)
    accumulator(D)
           |
       finisher()
           |
      final result
~~~

With a parallel stream and a **standard non-CONCURRENT collector**, the library can split the work into partitions. Each partition accumulates into its own container, and then the intermediate results are merged:

~~~text
             [A, B, C, D]
                  |
             split work
             /           \
          [A,B]         [C,D]
            |             |
       supplier()     supplier()
            |             |
       container 1    container 2
            |             |
       add(A),add(B)  add(C),add(D)
            |             |
            +----combiner-+
                    |
              merged state
                    |
                finisher
                    |
               final result
~~~

This diagram illustrates only one valid strategy. Java **does not guarantee** exactly two branches, a specific number of supplier calls, one container per CPU core, or a fixed container pinned to each worker thread. What matters is the contract of isolation and proper merging.

**Key point:** If a collector does not have the CONCURRENT characteristic, intermediate results must be used by the reduction process in a *serially thread-confined* manner: a single container is not updated concurrently by multiple accumulators. Thanks to this, **the container does not need to be a thread-safe structure**. Parallelism happens across independent containers; the combiner handles merging them.

## 2. Four components of a Collector and the meaning of T, A, R

Collector<T, A, R> has three type parameters:

| Symbol | Meaning | Example |
|---|---|---|
| T | Type of each Stream element | String, Sale |
| A | Type of the intermediate accumulation state | ArrayList<String>, MutableStats |
| R | Type of the result after completion | List<String>, Summary record |

The key functions:

| Function | Conceptual form | Responsibility |
|---|---|---|
| supplier | () -> A | Provides a **new container** each time it is called |
| accumulator | (A, T) -> void | Incorporates one element into the corresponding container |
| combiner | (A, A) -> A | Merges two intermediate containers into one valid container |
| finisher | A -> R | Converts intermediate state into the final result |

One way to build a reusable collector:

~~~java
Collector<T, A, R> custom = Collector.of(
        supplier,
        accumulator,
        combiner,
        finisher
);
~~~

This is an **illustrative signature**, not a standalone compilable file because T, A, R, and the four functional variables are not declared. The Collector.of(...) overloads accept the corresponding functions and optionally accept characteristics (Characteristics).

### Supplier as the accumulation container "factory"

~~~java
ArrayList::new
~~~

describes **creating a new ArrayList each time** the library requests one. For an ordinary collector, each container must start in an appropriate empty/neutral state.

Two non-equivalent expressions:

~~~java
// CORRECT: a new object is created every time supplier is called.
() -> new java.util.ArrayList<String>()

// WRONG: every call returns the exact same pre-existing object.
java.util.List<String> shared = new java.util.ArrayList<>();
() -> shared
~~~

These are **conceptual code snippets**, not statements placed sequentially in one program. A shared supplier as on the last line breaks the isolation model; in parallel, it can cause race conditions, wrong element counts, duplicated data, or structural corruption.

### Accumulator is the function; the new container is the state

The word **accumulator** is used both to refer to the function `(A, T) -> void` and conversationally to refer to container `A`. Distinguish them clearly:

- The accumulator function is shared logic that the framework can call many times.
- Container `A` is the intermediate state that must be isolated when the collector is non-concurrent.
- It is not necessary to create **a copy of the lambda function** per partition; what must be separated is the **mutable data** that the lambda operates on.

For instance, multiple calls to List::add use the same function, yet each call may operate on a different intermediate List.

## 3. The isolation rule: not equivalent to "one accumulator per thread"

Java documentation specifies that for a **non-concurrent collector**, intermediate objects returned by supplier, accumulator, or combiner must be used so that no two accumulation calls contend on the same object. Thus a privately created ArrayList can be used in a parallel reduction without synchronization on the ArrayList itself.

However, do not infer:

- **No guarantee of one container per thread:** the scheduler may change how work is partitioned; the number of tasks, threads, and containers can differ from the number of elements or CPU cores.
- **No guarantee each thread touches only one container over its lifetime:** think in terms of access ownership *at any given time*, without assuming thread affinity.
- **No guarantee on how many times supplier is called:** it may be once or many times depending on data and execution strategy.
- **No promise that combiner will always be called:** sequential pipelines usually do not need merging; some parallel execution strategies may also choose differently.
- **No promise that combiner runs in a fixed call order:** code must obey result-equivalence laws and preserve encounter order if required by the collector.

To verify correctness, treat supplier, accumulator, combiner, and finisher as an **algebraic contract**. Do not base your design on observing "today's run created four containers".

## 4. Example 1 — Separate ArrayList for each intermediate result

A minimal custom collector: each supplier creates an ArrayList; accumulator adds a String; combiner appends the right container's contents to the left container.

Create file **PartitionListCollector.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

public class PartitionListCollector {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh", "Chi", "Dung");

        Collector<String, List<String>, List<String>> collector =
                Collector.of(
                        ArrayList::new,
                        List::add,
                        (left, right) -> {
                            left.addAll(right);
                            return left;
                        }
                );

        List<String> result = names.parallelStream()
                .collect(collector);

        System.out.println("items=" + result);
        System.out.println("size=" + result.size());
    }
}
~~~

Compile and run with JDK 17+:

~~~text
javac --release 17 PartitionListCollector.java
java PartitionListCollector
~~~

Output:

~~~text
items=[An, Binh, Chi, Dung]
size=4
~~~

**Explanation of each component:**

1. **Supplier ArrayList::new:** each invocation creates a new List, initially empty.
2. **Accumulator List::add:** mutates only the List passed in, without writing to a global List variable.
3. **Combiner:** merges elements from right into left, then returns left; the result contains all elements from both branches.
4. **Finisher:** the three-function overload Collector.of(supplier, accumulator, combiner) uses an identity finisher; here both A and R are List<String>.
5. **Ordering:** the source List has an encounter order, and the collector does not declare UNORDERED, so the result must preserve element order when merging. Do not flip the merge to `right.addAll(left)` if you want to keep that order.

A plain ArrayList is not thread-safe, yet this collector **does not declare CONCURRENT**, so parallel usage here still obeys the contract because the framework guarantees isolation of intermediate state during the accumulation phase.

**What not to do:** add Collector.Characteristics.CONCURRENT just to "optimize" this collector. If the same ArrayList receives multiple List::add calls from different threads, the design will suffer from race conditions. The CONCURRENT characteristic is **the collector's safety promise**, not a directive asking the JVM to synchronize automatically.

### Why must the combiner return the merged result?

~~~java
// CORRECT for an ordered List collector:
(left, right) -> {
    left.addAll(right);
    return left;
}

// WRONG: drops all data on the right:
(left, right) -> left
~~~

Both snippets are **code fragments**. The buggy line may stay hidden in sequential streams because the combiner is not necessarily called; in parallel, data from multiple containers can be lost.

## 5. Identity, associativity, and result equivalence rules

A collector must produce equivalent results even as the framework organizes accumulation and merging across different valid partitionings.

### 5.1. Identity of the intermediate container

The supplier must create a neutral state. For a List, the neutral state is an empty List. For statistics (count, total), it is (0, 0).

If `a` is any accumulated result and `e` is an empty state created by the supplier, merging `a` with `e` must yield a result **equivalent** to `a`:

~~~text
combine(a, empty) ≡ a
~~~

The `≡` symbol here emphasizes **equal observable results**, not requiring the two object references to be identical. With a collector mutating mutable objects, the combiner may return one of the two objects or a new object as long as it obeys the contract.

### 5.2. Associativity of merging

For intermediate results a, b, c:

~~~text
combine(combine(a, b), c) ≡ combine(a, combine(b, c))
~~~

For an ordered List, list concatenation guarantees the same final contents when **moving parentheses**, provided the group order a, b, c is preserved. You must not arbitrarily reorder the three groups if the collector must preserve encounter order.

### 5.3. Accumulator and combiner must be compatible

If one partition holds elements x, y and another holds z, merging the two intermediate states must be equivalent to accumulating all elements directly according to the collector's ordering rules:

~~~text
stateLeft  = accumulate(empty, [x, y])
stateRight = accumulate(empty, [z])

finish(combine(stateLeft, stateRight))
      ≡ finish(accumulate(empty, [x, y, z]))
~~~

This is a **semantic** representation, not a Java API signature. For average calculation, never take the "average of two averages" when partition sizes differ; keep count and sum so merging is exact.

### 5.4. Avoid formulas relying on shared state

You cannot prove correctness on individual groups alone if the accumulator or combiner secretly reads/writes an external mutable variable. For instance, a shared counter creates schedule-dependent results, while appending a shared List can duplicate data.

**Associativity of merging**, **proper identity**, **stateless/non-interfering behavior**, and **container isolation** must be verified together.

## 6. Example 2 — Separate mutable accumulator, immutable final result

In a real-world scenario, we need to both count orders and sum total amounts by region. Design a mutable state used internally, while returning an immutable record upon completion.

- Input type T: Sale.
- Intermediate type A: MutableTotals.
- Result type R: Summary.
- Supplier creates each MutableTotals with count=0 and total=0.
- Accumulator adds one order into that specific MutableTotals.
- Combiner sums two MutableTotals and returns a valid intermediate result.
- Finisher turns MutableTotals into Summary.

Create file **PartitionedSalesReport.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class PartitionedSalesReport {
    record Sale(String region, long cents) {}
    record Summary(long count, long totalCents) {}

    static final class MutableTotals {
        private long count;
        private long totalCents;

        void add(Sale sale) {
            count++;
            totalCents += sale.cents();
        }

        MutableTotals merge(MutableTotals other) {
            count += other.count;
            totalCents += other.totalCents;
            return this;
        }

        Summary finish() {
            return new Summary(count, totalCents);
        }
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("North", 150),
                new Sale("South", 230),
                new Sale("North", 70),
                new Sale("West", 50)
        );

        Collector<Sale, MutableTotals, Summary> totalsCollector =
                Collector.of(
                        MutableTotals::new,
                        MutableTotals::add,
                        MutableTotals::merge,
                        MutableTotals::finish
                );

        Summary sequential = sales.stream()
                .collect(totalsCollector);

        Summary parallel = sales.parallelStream()
                .collect(totalsCollector);

        Map<String, Summary> byRegion = sales.parallelStream()
                .collect(Collectors.groupingBy(
                        Sale::region,
                        TreeMap::new,
                        totalsCollector
                ));

        System.out.println("sequential=" + sequential);
        System.out.println("parallel=" + parallel);
        System.out.println("byRegion=" + byRegion);
    }
}
~~~

Run:

~~~text
javac --release 17 PartitionedSalesReport.java
java PartitionedSalesReport
~~~

Output:

~~~text
sequential=Summary[count=4, totalCents=500]
parallel=Summary[count=4, totalCents=500]
byRegion={North=Summary[count=2, totalCents=220], South=Summary[count=1, totalCents=230], West=Summary[count=1, totalCents=50]}
~~~

**Why is this program correct in parallel?**

- Every time supplier is called, MutableTotals::new returns a separate object; there is no static field holding the state being updated.
- MutableTotals.add mutates only the state of the A object handed to it by the framework; it does not modify Sale or the source List.
- MutableTotals.merge combines count and totalCents by addition; both additions have neutral element 0 and are associative under Java integer semantics.
- MutableTotals.finish returns a new Summary record; consumers of collect receive a result detached from the internal accumulation object.
- With groupingBy(..., totalsCollector), each region group has its own downstream states. The final result is placed in a TreeMap so output key ordering is deterministic.

**Note on numeric types:** `long` still has a finite range; if business totals risk exceeding `long` limits or require exact decimals beyond the smallest unit, choose an appropriate type (such as BigInteger or BigDecimal with a clear rounding policy). Do not confuse "thread safety" with "overflow safety".

**Note on mutability:** the combiner mutates the left object and returns it; after combining, the framework does not keep using the discarded intermediate object in a way that violates the Collector contract. Applications must not retain external references to these containers outside the pipeline.

### Why not declare IDENTITY_FINISH?

In the example above:

~~~text
A = MutableTotals
R = Summary
~~~

These are two different types. The finisher performs an actual conversion, so **Collector.Characteristics.IDENTITY_FINISH must not be attached**. Doing so would permit the framework to skip the finisher under the characteristics contract and return an object of the wrong type R.

## 7. Two easily confused collect APIs

There are two common ways to collect:

### 7.1. Stream.collect(supplier, accumulator, combiner)

~~~java
ArrayList<String> result = names.parallelStream().collect(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> left.addAll(right)
);
~~~

This is a **code fragment** using `names` from section 4. In this Stream overload, the combiner is a **BiConsumer<R, R>**: it only updates the first object and returns no result. That is why the block form below is recognizable:

~~~java
(left, right) -> {
    left.addAll(right);
}
~~~

### 7.2. Stream.collect(Collector.of(...))

~~~java
Collector<String, List<String>, List<String>> collector =
        Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                }
        );
~~~

This is a **code fragment** similar to section 4. In Collector.of, the combiner is a **BinaryOperator<A>** and **must return** the merged state. You cannot copy a lambda written for the three-argument Stream overload directly into Collector.of without a return statement.

**How to choose?** For a one-off collection, Stream.collect(supplier, accumulator, combiner) may suffice. If you want a reusable Collector, downstream composition such as groupingBy, a separate finisher, or precise characteristics declarations, use Collector.of or implement Collector. For common problems, prefer standard collectors such as toList, groupingBy, counting, or summarizingInt rather than unnecessarily writing an equivalent collector yourself.

## 8. Collector.Characteristics: when may containers be shared?

Collector.Characteristics has three important characteristics:

| Characteristic | Meaning | Watch out for |
|---|---|---|
| CONCURRENT | Container supports multiple concurrent accumulator calls on **the same A object** | The accumulation code itself must be safe against concurrent access |
| UNORDERED | Collector result does not promise to preserve element encounter order | Do not use if order is a business requirement |
| IDENTITY_FINISH | Finisher is equivalent to the identity function; A can be used directly as R | Do not use if A and R differ or the finisher transforms data |

Never assume that marking CONCURRENT automatically makes ArrayList or HashMap safe. Characteristics are **descriptions of the contract the collector provides to the framework**.

### When does concurrent reduction occur?

Under the Stream API contract, concurrent reduction on a single container may be used when:

1. The Stream runs in parallel.
2. The Collector declares CONCURRENT.
3. The Stream is unordered **or** the Collector declares UNORDERED.

For a collector meeting these conditions, the framework **may** allow multiple threads to use the same container concurrently instead of always creating independent containers. Therefore, the rule of thumb "one separate accumulator per partition" **is no longer a universal description** for all Collectors.

For a collector that only has CONCURRENT without UNORDERED and an ordered source, do not assume concurrent accumulation breaking order is allowed. Only mark UNORDERED if the result does not care about order.

### Clear comparison of both cases

~~~text
Standard collector, non-CONCURRENT:
  task A -> mutable A1
  task B -> mutable A2
  task C -> mutable A3
  combiner(A1, A2, A3) -> one result
  Containers A1/A2/A3 need no synchronization during accumulation.

CONCURRENT collector, eligible unordered conditions:
  task A ----\
  task B -----+--> same container concurrently
  task C ----/
  Accumulator and structure A must natively support concurrency.
~~~

These are two **possible strategies**, not fixed execution schedules the JVM is forced to pick. Never count supplier or combiner invocations to draw rigid conclusions about the Java API.

## 9. Example 3 — A genuinely concurrent collector

To count occurrences of each string without needing order, you can use a concurrent collector. The following example stores intermediate results in ConcurrentHashMap<String, LongAdder>:

- ConcurrentHashMap supports concurrent map updates.
- computeIfAbsent selects the right LongAdder per key.
- LongAdder supports many concurrent increments, suited for statistical counters that do not require an instantaneously linearizable read during updates.
- The combiner is still properly implemented so the framework can choose a strategy that merges two intermediate containers.
- The finisher is called once accumulation finishes and builds a TreeMap<String, Long> for deterministic printing.

Create file **ConcurrentWordCount.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class ConcurrentWordCount {
    public static void main(String[] args) {
        List<String> words = List.of(
                "red", "blue", "red", "green", "blue", "red"
        );

        Collector<
                String,
                ConcurrentHashMap<String, LongAdder>,
                Map<String, Long>
        > concurrentCount = Collector.of(
                ConcurrentHashMap::new,
                (map, word) -> map.computeIfAbsent(
                        word, ignored -> new LongAdder()
                ).increment(),
                (left, right) -> {
                    right.forEach((word, count) ->
                            left.computeIfAbsent(
                                    word, ignored -> new LongAdder()
                            ).add(count.sum())
                    );
                    return left;
                },
                intermediate -> {
                    Map<String, Long> output = new TreeMap<>();
                    intermediate.forEach((word, count) ->
                            output.put(word, count.sum())
                    );
                    return output;
                },
                Collector.Characteristics.CONCURRENT,
                Collector.Characteristics.UNORDERED
        );

        Map<String, Long> custom = words.parallelStream()
                .unordered()
                .collect(concurrentCount);

        ConcurrentMap<String, Long> builtIn = words.parallelStream()
                .unordered()
                .collect(Collectors.groupingByConcurrent(
                        Function.identity(),
                        Collectors.counting()
                ));

        System.out.println("custom=" + custom);
        System.out.println("builtIn=" + new TreeMap<>(builtIn));
    }
}
~~~

Run:

~~~text
javac --release 17 ConcurrentWordCount.java
java ConcurrentWordCount
~~~

Output:

~~~text
custom={blue=2, green=1, red=3}
builtIn={blue=2, green=1, red=3}
~~~

**Differences from the ArrayList example:**

- The collector declares CONCURRENT and UNORDERED, so the accumulator **must** be safe even when the same Map/LongAdder is updated by multiple threads.
- LongAdder.sum() is not an atomic read while multiple threads are incrementing; here the finisher snapshots results **after** collection completes.
- The finisher returns Map<String, Long>, which differs from A; therefore IDENTITY_FINISH is not declared.
- Words are counted independently, so the result does not depend on encounter order. TreeMap merely ensures deterministic output.
- Collectors.groupingByConcurrent(..., counting()) already provides a standard collector for this requirement; the custom example illustrates thread-safety boundaries, not necessarily the simplest default choice.

**Do not use concurrency when business logic requires element order.** If you want a list of names preserving encounter order, a regular collector with List and a proper combiner is much clearer.

## 10. Common mistakes with per-partition accumulators

### 10.1. Supplier returns the same shared object

~~~java
List<String> shared = new ArrayList<>();

Collector<String, List<String>, List<String>> broken =
        Collector.of(
                () -> shared,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                }
        );
~~~

**Counterexample snippet; do not run on real data.** When supplier is called multiple times, every branch receives the same object. The combiner may merge the object with itself, duplicating data; if accumulated concurrently into a single ArrayList, race conditions can occur. **Supplier must return a truly new container**, not a reference to a shared field/static variable.

### 10.2. Using reduce with a shared mutable identity

~~~java
// COUNTEREXAMPLE: using reduce with a mutable ArrayList as identity.
List<String> broken = names.parallelStream().reduce(
        new ArrayList<String>(),
        (list, name) -> {
            list.add(name);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
~~~

This snippet uses `names` as a List<String> like section 4. Unlike Collector.supplier(), the reduce(identity, accumulator, combiner) overload accepts **a single identity value** to pass to branches, not a factory function creating new containers. With a mutable identity, branches can all receive references to that same object. Use `collect` to perform mutable reduction.

### 10.3. Mutating an external result variable

~~~java
// COUNTEREXAMPLE: the same List is mutated outside the collect mechanism.
List<String> shared = new ArrayList<>();
names.parallelStream().forEach(shared::add);
~~~

ArrayList is not safe under concurrent updates. The right solution for keeping elements is `names.parallelStream().collect(Collectors.toList())`, or `names.parallelStream().toList()` if you want an unmodifiable List (Stream.toList since Java 16).

Note: synchronizing `shared` might address one specific race issue, yet it does not replace properly designing the supplier, accumulator, combiner contract and order-preserving result.

### 10.4. Combiner drops a branch

~~~java
// WRONG: elements in right are discarded.
(left, right) -> left
~~~

For collectors tested only with sequential streams, the bug may remain hidden. Run parallel tests and compare results to expose discrepancies.

### 10.5. Combiner returns the wrong object or wrong order

If a collector builds a List from an ordered stream, a combiner appending right before left can reverse partition order. Even when the element count is right, the result is wrong if the contract requires preserving encounter order. If order does not matter, specify UNORDERED when the collector actually satisfies that property.

### 10.6. Marking CONCURRENT just because the container is ConcurrentHashMap

Using ConcurrentHashMap is not enough if the values inside are unsynchronized ArrayLists being updated concurrently, or if there is another global sum variable. Every accumulator operation on **the same A** must be safe under concurrency; that includes nested values, structures inside, combiner correctness, and result snapshotting.

### 10.7. Marking IDENTITY_FINISH when A must be transformed into R

When A is MutableTotals and R is Summary, the finisher performs real work. Attaching IDENTITY_FINISH is a false declaration and can cause the result to be cast to the wrong type or skip finalization logic.

### 10.8. Relying on container counts, thread IDs, or log order

Printing `Thread.currentThread().getName()` or counting supplier calls to **observe a single run** can be useful for experimentation, yet it is not proof that Java always creates one accumulator per core/thread/partition. ForkJoinPool and the Stream library may select different execution schedules depending on input size, Stream source, JDK, or environment.

### 10.9. State without an identity or associative combiner

For example, accumulating an average by keeping "current average" and combining two averages by dividing their sum by two fails when partitions have unequal sizes. Store count and sum, and compute the average in the finisher. With `double`, remember floating-point error when grouping changes; choose an appropriate computation strategy when high precision is required.

## 11. When to use standard collectors

Custom collectors demonstrate how implementations work, yet you do not need to rewrite standard APIs just to collect into a List or count elements. Some choices:

| Need | Suitable solution |
|---|---|
| Collect elements into a List in encounter order | Collectors.toList(), or Stream.toList() if an unmodifiable List is wanted |
| Create a specific mutable List | Collectors.toCollection(ArrayList::new) |
| Count elements | Collectors.counting() |
| Sum integer fields | Collectors.summingInt/summingLong or primitive Stream.sum() |
| Group by key | Collectors.groupingBy(classifier, downstream) |
| Group in parallel, encounter order not needed | Consider groupingByConcurrent if appropriate |
| Create custom statistical result with A differing from R | Collector.of(supplier, accumulator, combiner, finisher) |
| Collect with concurrent container having custom rules | Collector with CONCURRENT only when all updates to A are proven safe |

**Optimization:** `parallelStream` is not always faster than `stream`. Creating multiple containers and running the combiner also carry cost; a concurrent collector can reduce merging overhead in some workloads while increasing contention when elements hit the same key. Measure with real data after ensuring business correctness.

## 12. How to verify whether a custom Collector is correct

### Functional checks

1. Empty input: supplier creates a neutral state, finisher returns a sensible result.
2. Single-element input: accumulator produces the right result.
3. Multi-element input: container merging preserves full counts and values.
4. Input with uneven partitions: count, sum, average, and order (if applicable) are right.
5. Compare sequential and parallel on a fixed dataset: results are equivalent per collector contract.
6. For non-UNORDERED collectors, ensure encounter order is preserved from an ordered source.
7. For CONCURRENT collectors, verify results under concurrent load and confirm internal structures are genuinely thread-safe, rather than checking only the outer Map type.
8. Test arithmetic limits (overflow, floating point) and null inputs if the data domain can contain them.

### Contract checks

- Does Supplier **on each call** create a new independent intermediate object?
- Does Accumulator write only to the A passed in, without mutating the source or shared variables?
- Does Combiner both retain all data and merge in the right order when needed?
- Does merging with an empty container via combiner remain equivalent to the initial state?
- Is the merge operation associative with respect to observable results?
- Is Finisher allowed to convert A into R, and do characteristics reflect that accurately?
- Is CONCURRENT marked while the accumulator is not yet safe on the same A?

**Note on test limitations:** seeing correct results across a few parallel runs does not prove the total absence of race conditions. Whenever a collector uses shared data or concurrency, reason about access ownership, use proper synchronization primitives/collections, and write tests strong enough to expose bugs under load.

## 13. Self-check questions

**Question 1.** Why can ArrayList::new be used in Collector.of for parallelStream even though ArrayList is not thread-safe?

*Answer hint:* Because the collector is non-CONCURRENT, the framework isolates intermediate containers during the accumulation phase and uses the combiner to merge them. Each supplier call creates a new ArrayList.

**Question 2.** Is the supplier in parallelStream guaranteed to be called exactly as many times as the number of threads or CPU cores?

*Answer hint:* No. Container counts and partitioning are implementation details; what must be preserved is the isolation/merging contract.

**Question 3.** Why is `() -> sharedList` a wrong supplier for an ordinary collector?

*Answer hint:* Every call returns the same object, causing branches to share mutable state and potentially making the combiner merge an object with itself or multiple threads mutate the same List.

**Question 4.** What is the difference between the combiners of `Stream.collect(supplier, accumulator, combiner)` and `Collector.of(supplier, accumulator, combiner)`?

*Answer hint:* In the three-argument Stream.collect overload, combiner is BiConsumer<R,R> and returns no result. In Collector.of, combiner is BinaryOperator<A> and must return the merged container.

**Question 5.** When may the accumulator be called concurrently on the same container?

*Answer hint:* When the collector genuinely supports CONCURRENT and the collection satisfies the ordering conditions; the accumulator and all of state A must be safe when multiple threads update concurrently.

**Question 6.** If the finisher turns MutableTotals into a Summary record, may IDENTITY_FINISH be declared?

*Answer hint:* No. The two types differ and the finisher must execute to transform the result.

**Question 7.** Can a combiner that returns left without merging right always be caught immediately by a sequential stream test?

*Answer hint:* Not necessarily; a sequential stream might never call the combiner. Check the contract and test parallel/partitioned cases.

## 14. Takeaways when designing a custom Collector

"A separate accumulator per partition" is a mental model for **isolated intermediate results in a non-concurrent collector**: supplier creates a new state, accumulator updates that exact state, combiner merges states, and finisher produces the final result. This mental model suffices to write `Collector.of` safely with non-thread-safe mutable containers in parallel Streams.

What to avoid is turning that mental model into assumptions about exact thread counts, execution schedules, or container counts. If a collector declares CONCURRENT and meets the conditions for concurrent reduction, multiple accumulator calls **may actively share a single container**. In that case, the design must guarantee concurrency safety inside the container from the ground up.

## Current Java API references

- Oracle Java SE 25 — Collector: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.html
- Oracle Java SE 25 — Collector.Characteristics: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.Characteristics.html
- Oracle Java SE 25 — Stream.collect: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Oracle Java SE 25 — Package java.util.stream, Mutable reduction and Concurrency: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- Oracle Java SE 25 — Collectors: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html