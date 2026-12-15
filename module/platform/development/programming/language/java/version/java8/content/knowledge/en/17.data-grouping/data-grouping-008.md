# `groupingByConcurrent` and `toConcurrentMap` in Java Stream

When processing many elements with `parallelStream()`, collecting into a `Map` can spend time merging intermediate maps. Java provides two **concurrent** collectors in `java.util.stream.Collectors` so multiple tasks can contribute directly to a `ConcurrentMap`: `groupingByConcurrent` for **one key → a group/aggregated value**, and `toConcurrentMap` for **one key → one value**, optionally merging on duplicate keys.

Both APIs have existed since Java 8 and **continue to be used in modern Java**. The most important point is understanding the trade-off: support for concurrent reduction versus no *encounter order* guarantee. Having a `ConcurrentMap` as the result also does not mean every value stored inside the map is automatically safe when modified from multiple threads.

## 1. Distinguishing four common collectors

| Collector | Result type | When multiple elements share a key | Concurrent reduction | Ordering |
| --- | --- | --- | --- | --- |
| `groupingBy(classifier)` | `Map<K, List<T>>` | Keeps elements in the group | Collector lacks `CONCURRENT` | With an ordered source, downstreams like `toList()` can preserve encounter order within each group |
| `groupingByConcurrent(classifier)` | `ConcurrentMap<K, List<T>>` | Keeps elements in the group | Has `CONCURRENT` and `UNORDERED` | Does not guarantee element order within each group |
| `toMap(key, value)` | `Map<K, V>` | Throws `IllegalStateException` by default on duplicate keys; other overloads take a merge function | Collector lacks `CONCURRENT` | Does not guarantee key iteration order unless a map is specified |
| `toConcurrentMap(key, value)` | `ConcurrentMap<K, V>` | Throws `IllegalStateException` by default on duplicate keys; other overloads take a merge function | Has `CONCURRENT` and `UNORDERED` | Does not guarantee encounter order |

Note: `groupingByConcurrent` **is not an automatic replacement** for `groupingBy`; `toConcurrentMap` **is not an automatic replacement** for `toMap`. They solve problems with different ordering and execution characteristics. If groups must preserve exact source order, consider `groupingBy` with an ordered downstream and measure performance on real data.

In `groupingByConcurrent`, the element count per group remains accurate for valid data; what is not promised is the **order** of elements in each list. When a report must be output in a specific order, sort **after collection** by business key or attribute.

## 2. When does concurrent reduction actually happen?

A `Collector` with the `CONCURRENT` characteristic allows `Stream.collect` to accumulate concurrently into the same result container. However, **simply labeling a collector as concurrent does not make a stream run in parallel**.

By the Stream API contract, concurrent reduction takes place when:

1. The stream runs in **parallel** (`parallelStream()` or `stream().parallel()`).
2. The collector has `Collector.Characteristics.CONCURRENT`.
3. The stream is unordered **or** the collector has `Collector.Characteristics.UNORDERED`.

`groupingByConcurrent` and `toConcurrentMap` satisfy the second and third conditions. With a `List` source, using `parallelStream()` lets multiple elements be processed concurrently without merging all sub-maps the way some regular collectors do. How the scheduler splits tasks is an implementation detail and cannot be relied upon to determine the "first/last element."

~~~java
ConcurrentMap<String, Long> countByCity = people.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Person::getCity,
        Collectors.counting()
    ));
~~~

This is **illustrative code**, assuming `people` and `Person#getCity()` are defined. Each city key gets a count value; the return type is `ConcurrentMap<String, Long>`. `Collectors.counting()` acts as the downstream; no manual `synchronized` is needed around `collect`.

**Performance perspective:** concurrent reduction can cut combiner overhead from merging many `Map`s, yet still incurs synchronization/contention costs on keys. Small sources, cheap processing, few keys, or one heavily skewed key can make the parallel version **slower**. Draw performance conclusions only after measuring with representative data.

## 3. `groupingByConcurrent`: grouping multiple elements by a key

### 3.1. One parameter: retaining elements per group

~~~java
ConcurrentMap<String, List<Order>> byRegion = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(Order::getRegion));
~~~

This is an **illustrative snippet**; `Order` and `orders` belong to a separate program. The `classifier` is a function extracting the `region` key from each element; the result is a `ConcurrentMap` where each key maps to its group of orders.

For example, region codes `north, south, north` form two groups. The size of `north` is 2, yet you **must not assert which element `list.get(0)` is** when running in parallel. With concurrent grouping, element order within the same group is not guaranteed.

### 3.2. Two parameters: grouping with a downstream aggregation

~~~java
ConcurrentMap<String, Long> count = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Order::getRegion,
        Collectors.counting()
    ));
~~~

Common downstreams:

- `Collectors.counting()`: element count per group (`Long`).
- `Collectors.summingInt(Order::getQuantity)`: total quantity per group (`Integer`).
- `Collectors.mapping(Order::getSku, Collectors.toSet())`: set of SKUs per region; avoids duplicate SKUs in the set.
- `Collectors.mapping(Order::getSku, Collectors.toList())`: list of SKUs (duplicates possible), **no ordering guaranteed**.
- `Collectors.maxBy(Comparator.comparingInt(Order::getQuantity))`: order with largest quantity per group, return type `Optional<Order>`.

All snippets above are **illustrative code**. When using `maxBy` with multiple records comparing equal, add a tie-breaker rule if a deterministic choice is required. When using `summingInt`, watch out for `int` overflow on large sums.

### 3.3. Three parameters: choosing the target `ConcurrentMap`

~~~java
ConcurrentMap<String, Long> countByRegion = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Order::getRegion,
        ConcurrentSkipListMap::new,
        Collectors.counting()
    ));
~~~

`ConcurrentSkipListMap` enables iterating **keys sorted by comparator/natural ordering**. This is **key** iteration order; it does not make elements inside downstream lists ordered.

`mapFactory` must supply a new, empty `ConcurrentMap` compatible with the key/value types. `HashMap::new`, `LinkedHashMap::new`, and `TreeMap::new` do not satisfy this overload's `ConcurrentMap` type bound. Use `ConcurrentHashMap::new` (no key ordering guaranteed) or `ConcurrentSkipListMap::new` (ordered keys) depending on your goal. Any comparator-based factory must align with the business definition of key equivalence.

## 4. `toConcurrentMap`: one value per key

Unlike `groupingByConcurrent(classifier)`, `toConcurrentMap` produces a single value `V` for each key `K`. If multiple elements map to the same key, an **explicit merge policy** is required.

### 4.1. Two parameters: keys required to be unique

~~~java
ConcurrentMap<String, User> byId = users.parallelStream()
    .collect(Collectors.toConcurrentMap(
        User::getId,
        Function.identity()
    ));
~~~

This is **illustrative code**, assuming `User` and `users` are defined. For two elements with equal keys per `equals`, the default collector throws `IllegalStateException`. Running in parallel does not make duplicate keys disappear, and exceptions may be surfaced via parallel task handling; do not depend on specific exception message text.

Use this form when keys **must be unique** and you want to detect invalid data. Do not use it merely "hoping the input has no duplicates."

### 4.2. Three parameters: merging values on duplicate keys

~~~java
ConcurrentMap<String, Integer> quantityBySku = orders.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Order::getSku,
        Order::getQuantity,
        Integer::sum
    ));
~~~

`keyMapper` extracts SKU, `valueMapper` extracts quantity, and `mergeFunction` merges **two `Integer` values** when elements share an SKU. If an SKU has quantities `2, 3, 4`, the sum is `9` regardless of the order in which pairs are merged (within non-overflow bounds).

Some merge policies:

~~~java
Integer::sum                    // sum quantities
Integer::max                    // pick largest quantity
(a, b) -> a                     // keep one value; "first" is undefined wrt encounter order
(a, b) -> b                     // keep one value; "last" is undefined wrt encounter order
~~~

**Do not use `(a,b)->a` or `(a,b)->b` to pick the "first/last record in the list" when the collector is unordered.** If you need the "latest record," use a timestamp attribute and a clear tie-breaker rule, such as choosing by `updatedAt` then `id`; never depend on which task merges first.

The merge function should be **stateless, non-interfering, and associative** so results remain accurate during parallel splitting/merging. Operations like `Integer::sum` and `Integer::max` are far more suitable than picking an arbitrary side when business logic needs deterministic results.

### 4.3. Four parameters: choosing the result map

~~~java
ConcurrentMap<String, Integer> totals = orders.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Order::getSku,
        Order::getQuantity,
        Integer::sum,
        ConcurrentSkipListMap::new
    ));
~~~

The illustrative snippet above builds a map with ordered **keys**. If ordering does not matter, use `ConcurrentHashMap::new` or omit `mapFactory`.

Note: `toConcurrentMap` **does not retain multiple separate values for the same key**. If you want all orders in a group, `groupingByConcurrent` is the direct model.

## 5. Complete Java example: grouping, counting, merging, and duplicate keys

Save as **`ConcurrentCollectorsDemo.java`**. Code uses only Java 8 APIs; compiles/runs on JDK 17+.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.stream.Collectors;

public class ConcurrentCollectorsDemo {

    static final class Purchase {
        private final String region;
        private final String sku;
        private final int quantity;

        Purchase(String region, String sku, int quantity) {
            this.region = region;
            this.sku = sku;
            this.quantity = quantity;
        }

        String getRegion() {
            return region;
        }

        String getSku() {
            return sku;
        }

        int getQuantity() {
            return quantity;
        }
    }

    public static void main(String[] args) {
        List<Purchase> purchases = Arrays.asList(
                new Purchase("north", "A", 2),
                new Purchase("south", "B", 4),
                new Purchase("north", "C", 3),
                new Purchase("south", "D", 1),
                new Purchase("north", "A", 5)
        );

        ConcurrentMap<String, List<Purchase>> groups =
                purchases.parallelStream().collect(
                        Collectors.groupingByConcurrent(Purchase::getRegion));

        Map<String, Integer> sizes = new TreeMap<>();
        groups.forEach((region, rows) -> sizes.put(region, rows.size()));

        ConcurrentMap<String, Long> counts =
                purchases.parallelStream().collect(
                        Collectors.groupingByConcurrent(
                                Purchase::getRegion,
                                Collectors.counting()
                        ));

        ConcurrentMap<String, List<String>> skus =
                purchases.parallelStream().collect(
                        Collectors.groupingByConcurrent(
                                Purchase::getRegion,
                                Collectors.mapping(
                                        Purchase::getSku,
                                        Collectors.toList()
                                )
                        ));
        List<String> northSkus = new ArrayList<>(skus.get("north"));
        Collections.sort(northSkus);

        ConcurrentMap<String, Integer> totals =
                purchases.parallelStream().collect(
                        Collectors.toConcurrentMap(
                                Purchase::getRegion,
                                Purchase::getQuantity,
                                Integer::sum
                        ));

        ConcurrentMap<String, Integer> sortedTotals =
                purchases.parallelStream().collect(
                        Collectors.toConcurrentMap(
                                Purchase::getRegion,
                                Purchase::getQuantity,
                                Integer::sum,
                                ConcurrentSkipListMap::new
                        ));

        ConcurrentMap<String, Long> sortedCounts =
                purchases.parallelStream().collect(
                        Collectors.groupingByConcurrent(
                                Purchase::getRegion,
                                ConcurrentSkipListMap::new,
                                Collectors.counting()
                        ));

        System.out.println("groupSizes = " + sizes);
        System.out.println("counts = " + new TreeMap<>(counts));
        System.out.println("northSkusSorted = " + northSkus);
        System.out.println("totals = " + new TreeMap<>(totals));
        System.out.println("sortedTotals = " + sortedTotals);
        System.out.println("sortedCounts = " + sortedCounts);

        try {
            purchases.parallelStream().collect(
                    Collectors.toConcurrentMap(
                            Purchase::getRegion,
                            Purchase::getQuantity
                    ));
            System.out.println("duplicates = unexpectedly accepted");
        } catch (IllegalStateException ex) {
            System.out.println("duplicates = IllegalStateException");
        }
    }
}
~~~

Run with:

~~~bash
javac -encoding UTF-8 ConcurrentCollectorsDemo.java
java ConcurrentCollectorsDemo
~~~

Expected **deterministic** output:

~~~text
groupSizes = {north=3, south=2}
counts = {north=3, south=2}
northSkusSorted = [A, A, C]
totals = {north=10, south=5}
sortedTotals = {north=10, south=5}
sortedCounts = {north=3, south=2}
duplicates = IllegalStateException
~~~

**Why doesn't the output depend on parallel execution order?**

- `sizes` counts the elements in each group after collection finishes and puts keys into a `TreeMap` for fixed-order printing.
- `counts` counts `north=3` and `south=2`, independent of which element accumulated first.
- `northSkus` **is copied and sorted after collect**, because `groupingByConcurrent` does not guarantee encounter order. It contains two `A`s and one `C`, yielding `[A, A, C]`.
- `totals` computes `north: 2+3+5=10`, `south: 4+1=5`. `Integer::sum` is an appropriate merge rule.
- `sortedTotals` and `sortedCounts` use `ConcurrentSkipListMap::new`, so printed **key** order is `north` before `south`.
- The two-parameter `toConcurrentMap` has no merge policy, so when two elements share `region`, it throws `IllegalStateException`. The example prints only the exception type to avoid depending on exact JDK message wording.

Never evaluate concurrent collectors by running `System.out.println(map)` and relying on the incidental order of `ConcurrentHashMap`. Verify individual keys, values, group sizes, or sort to produce reproducible output.

## 6. How safe is a concurrent map?

### 6.1. `ConcurrentMap` is safe for map operations, not automatically for mutable values

Given:

~~~java
ConcurrentMap<String, List<Order>> byRegion =
    orders.parallelStream().collect(
        Collectors.groupingByConcurrent(Order::getRegion));
~~~

`ConcurrentMap` provides thread-safe operations at the **map level**. However, per Oracle's contract, **there is no guarantee that each group's `List` is thread-safe**. The collector must handle accumulation properly while `collect` runs; that **does not grant permission** for other code to keep calling `list.add(...)` concurrently on the same list after `collect` finishes.

If multiple threads will continue updating groups, design a dedicated synchronization model (such as an appropriate concurrent data structure or synchronized API with a clear contract). Merely storing a `List` reference inside a `ConcurrentMap` does not make `List` methods thread-safe.

### 6.2. After getting the result, prefer atomic per-key updates

~~~java
ConcurrentMap<String, Integer> totals = new ConcurrentHashMap<>();

totals.merge("north", 2, Integer::sum);
totals.merge("north", 3, Integer::sum);
// totals.get("north") == 5
~~~

This snippet is expression-standalone but requires importing `java.util.concurrent.ConcurrentMap` and `ConcurrentHashMap`. `merge` expresses key-based updates better than a "`get` → compute → `put`" sequence when multiple threads write concurrently. With `ConcurrentHashMap`, atomic compound operations are provided with proper concurrency guarantees; always read the specific map and remapping function contracts.

**Do not mutate the source map being traversed in a pipeline.** Classifier, value mapper, and merge functions should not interfere with the stream source, depend on external mutable state, or perform I/O with hard-to-control side effects.

### 6.3. Nulls and key domains

In standard `ConcurrentHashMap` and `ConcurrentSkipListMap` implementations, **null keys and null values are rejected**. `groupingByConcurrent` with a classifier returning `null` can throw `NullPointerException`; `toConcurrentMap` with a key mapper or value mapper returning `null` can likewise fail. Filter invalid data or choose an explicit representation for "missing value" instead of passing nulls into the collector.

For `ConcurrentSkipListMap`, keys must also be comparable by natural ordering or a comparator. The comparator defines when two keys are equivalent; if the comparator treats two distinct keys as equal, values may merge under the same logical key.

### 6.4. Merge functions and non-deterministic ordering

~~~java
(first, later) -> first
(first, later) -> later
~~~

These policies do not mean "first/last record of the `List`" for an unordered concurrent collector. If records have `updatedAt`, define a rule picking the later timestamp with an `id` tie-breaker so the result is invariant to combination order. When a merge operation is non-associative or has side effects, parallel runs can yield different results across executions.

For floating-point numbers, adding `double` values in different orders can change results due to rounding; when exact bitwise-reproducible arithmetic is required, design a different aggregation strategy and test empirically.

## 7. Choosing a collector by goal

### When multiple elements per group are needed

Use `groupingByConcurrent(classifier)` if:

- Data is large enough for parallel processing to pay off.
- Element order within groups is not needed.
- Groups can accumulate concurrently.
- You want a `ConcurrentMap<K,List<T>>` after collection.

If exact encounter order must be preserved, prefer `groupingBy(...)` (or sort results after `collect` if ordering by an attribute is required). If only counts or sums are needed, downstreams like `counting()` and `summingInt()` avoid storing whole lists.

### When exactly one value per key is needed

Use `toConcurrentMap(keyMapper, valueMapper, mergeFunction)` if:

- Each key needs a numeric value or a record merged by a clear rule.
- The merge function is associative/stateless and independent of task ordering.
- Encounter-order preservation is not required.
- You want the result under the `ConcurrentMap` contract.

If keys must be unique, use the **two-parameter** overload to fail fast; if duplicate keys are valid, provide a **merge** function. If all values for a key should be kept, switch to a grouping collector instead of dropping data during merge.

### When key ordering is needed

- Want sorted keys while still using a concurrent collector: use the overload with `ConcurrentSkipListMap::new`.
- Only need sorted final output: collect into a regular map and iterate via `new TreeMap<>(result)` or sort `entrySet` after `collect`.
- Do not confuse sorted keys with encounter order of elements inside each group.

## 8. Costs, contention, and how to measure

Assume `n` elements and `k` distinct keys:

- Hashing and inserting into a hash map has expected cost near `O(n)` with good hash distribution and cheap classifier/merge functions; this is a typical complexity trend, not an API guarantee.
- `groupingByConcurrent(classifier)` retains **every element** in lists, so memory scales with total dataset size, roughly `O(n)` plus map overhead.
- `groupingByConcurrent(classifier, counting())` and `toConcurrentMap(..., Integer::sum)` can store just one aggregated value per key, typically near `O(k)` (excluding source memory).
- `ConcurrentSkipListMap` maintains key ordering with operations typically around `O(log k)`, giving different overhead than `ConcurrentHashMap`.
- **Hot keys:** if most elements hit the same key, many threads may contend to update that key's value. Many reasonably distributed keys generally scale better.
- **Heavy downstreams:** `counting()`, `mapping(...)`, complex computations, or heavy object allocation affect throughput. A concurrent collector does not guarantee that an arbitrary downstream runs without cross-thread coordination.
- **Small sources:** task splitting and coordination overhead can exceed gains. Replacing `stream()` with `parallelStream()` requires benchmark numbers, not blind optimization.

Measure throughput, latency, and memory on representative data, and compare results by **logical content** rather than display order. For serious benchmarking, use JMH, warm up the JVM, and test multiple sizes and key distributions. Do not draw conclusions from a single `System.nanoTime()` run.

## 9. Common pitfalls to avoid

1. **Assuming the name `groupingByConcurrent` makes inner `List`s thread-safe.** Only `ConcurrentMap` has concurrency guarantees at the map level; inner lists are not guaranteed safe for concurrent writes outside the collector.
2. **Relying on appearance order.** `groupingByConcurrent` and `toConcurrentMap` are unordered collectors. Do not expect the first group element or `(a,b)->a` to be the source's "first row."
3. **Confusing duplicate keys with an inevitable error.** Duplicate keys are normal for `groupingByConcurrent` because elements are grouped together; duplicate keys only fail on two-arg `toConcurrentMap`, or require a merge rule on the other overloads.
4. **Passing the wrong map supplier.** Concurrent overloads require a `ConcurrentMap` and reject `HashMap::new`, `TreeMap::new`, or `LinkedHashMap::new`.
5. **Letting mappers return null.** Common concurrent map implementations forbid null keys and values, failing during `collect`; validate and handle missing data beforehand.
6. **Merging with non-associative or stateful functions.** Results can vary with splitting/merging and scheduling; uphold parallel reduction rules.
7. **Believing a safe `Map` implies safe `value`s.** `ConcurrentMap<String, ArrayList<...>>` does not automatically protect `ArrayList.add` calls.
8. **Using parallel everywhere.** Key skew, overhead, and downstream contention can degrade performance; benchmark first.
9. **Confusing `sorted keys` with ordered groups.** `ConcurrentSkipListMap` guarantees only key iteration order; `List` element order remains unguaranteed.
10. **Ignoring arithmetic and edge cases.** `Integer::sum` can overflow `int`; an empty stream returns an empty map; a classifier mapping everything to one key creates a hot key; nulls cause the collector to fail.

## 10. Adoption checklist

1. Do you want **multiple elements grouped** or **one value per key**? Choose `groupingByConcurrent` or `toConcurrentMap` to match the model.
2. If choosing `toConcurrentMap`, can keys collide? If so, define a merge policy tied to business rules.
3. Is encounter order required? If yes, choose an ordered collector or define post-collect sorting.
4. Are classifier/keyMapper/valueMapper/merge stateless, side-effect-free, and parallel-safe?
5. Are there cases of null keys/values, inconsistent comparators, or numeric overflow?
6. If using a list downstream, will anything mutate those lists concurrently after `collect`? If yes, add explicit synchronization.
7. Are sorted keys needed? If yes, consider `ConcurrentSkipListMap::new` or a separate sort step.
8. Is the source large enough, key spread wide enough, and work heavy enough for parallelism to help? Measure before deciding.

**Takeaway:** `groupingByConcurrent` creates **groups by key**; `toConcurrentMap` creates **one value per key** and resolves collisions with a merge rule. Both support concurrent reduction yet **do not guarantee encounter order**, and data structures stored inside the `ConcurrentMap` must be evaluated for thread safety separately.

## Official documentation

- [Oracle Java API — `Collectors.groupingByConcurrent` and `Collectors.toConcurrentMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java API — `java.util.stream`: Concurrent reduction, ordering, and associativity](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java API — `Collector.Characteristics`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.Characteristics.html)
- [Oracle Java API — `ConcurrentMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html)
