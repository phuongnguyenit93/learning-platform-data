# When to reuse standard collectors instead of writing a custom `Collector`

In the Java Stream API, a **collector** defines how elements of a stream are gathered into a result: a list, set, map, string, statistics, or another aggregate structure. `Collectors` already provides standard collectors along with **combinators** to solve the vast majority of practical needs. When designing a custom `Collector`, the first question to answer is: **can the requirement be expressed accurately using one or more standard collectors?**

Usually you should **reuse standard collectors whenever the API supports the behavior and the contract regarding order, result type, empty data, uniqueness, mutability, and parallelism all match**. Only consider `Collector.of(...)` or a custom `Collector` implementation when there is a specialized accumulation rule that standard compositions cannot express cleanly or that incurs unacceptable overhead. This approach applies from Java 8 through current JDKs.

## 1. Why prefer standard collectors?

`Stream.collect(collector)` is a **terminal operation**. By API contract, a collector has the following components:

| Component | Role |
| --- | --- |
| `supplier()` | Creates a new, independent accumulation container |
| `accumulator()` | Adds an element to the accumulation container |
| `combiner()` | Merges two accumulated results, crucial for parallel processing |
| `finisher()` | Converts the accumulation container into the final result |
| `characteristics()` | Declares properties genuinely guaranteed, such as `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH` |

When writing your own collector, you must guarantee the **identity** and **associativity** laws, container independence, and equivalence between sequential runs and split-and-merge runs. Standard collectors reduce the number of rules you have to prove and maintain yourself.

**Example:** if you only need to join product names with a separator, `Collectors.joining(", ")` already handles accumulation, separators, and merging partial results. Writing `Collector.of(StringBuilder::new, ...)` just for this adds code and risks `combiner` bugs without adding value.

```java
List<String> names = Arrays.asList("Book", "Pen", "Bag");
String text = names.stream().collect(Collectors.joining(", "));
// "Book, Pen, Bag"
```

The snippet above is an illustrative example assuming `import java.util.*;` and `import java.util.stream.*;`.

## 2. Decision flow before creating a custom collector

Answer in order:

1. **Only need a simple terminal result?** For counting, checking predicates, or finding min/max, streams already have `count()`, `anyMatch()`, `allMatch()`, `min()`, and `max()`. No need to wrap every problem in a collector.
2. **Need a collection or map?** Choose `toList()`, `toSet()`, `toCollection(factory)`, or `toMap(...)`.
3. **Need to group or split into two branches by a condition?** Choose `groupingBy(...)` or `partitioningBy(...)`, adding a downstream collector if needed.
4. **Need aggregate metrics?** Look at `counting()`, `summingInt/Long/Double()`, `averagingInt/Long/Double()`, `summarizingInt/Long/Double()`, `minBy()`, `maxBy()`.
5. **Need to transform values before collecting, or post-process the result?** Look at `mapping(...)` and `collectingAndThen(...)`. On Java 9+, there are also `filtering(...)` and `flatMapping(...)`; Java 12+ has `teeing(...)`.
6. **None of the above guarantee the right output contract or they allocate overly large intermediate data?** Only then design a custom collector, clearly specifying its accumulation container, merge strategy, parallel characteristics, and equivalence tests.

**You do not always need `collect()` for every computation.** For example:

```java
long count = orders.stream().filter(o -> o.getAmount() >= 100).count();
```

Here `count()` is the simplest and clearest terminal operation. The `orders` variable and `Order` class will be defined in the complete example at the end of the lesson.

## 3. Choosing standard collectors by output type

| Desired result | Start with | Contract notes |
| --- | --- | --- |
| `List<T>` | `Collectors.toList()` | Does not promise concrete implementation or mutability |
| Specific `ArrayList<T>` | `Collectors.toCollection(ArrayList::new)` | Explicitly selects a mutable collection type |
| `Set<T>` | `Collectors.toSet()` | Does not promise iteration order or implementation |
| Set preserving encounter order | `toCollection(LinkedHashSet::new)` | For sources with encounter order, especially sequential streams |
| Sorted Set | `toCollection(TreeSet::new)` | Pay close attention to comparator governing both order and equality |
| `Map<K,V>` | `toMap(keyMapper, valueMapper, mergeFunction, mapFactory)` | Explicitly specify duplicate-key handling and key ordering |
| Multiple elements per key | `groupingBy(classifier, downstream)` | Choose a downstream collector to build each group's value |
| Two groups by `boolean` | `partitioningBy(predicate, downstream)` | Always contains both `true` and `false` keys, even for empty groups |
| Concatenated string from text elements | `joining(delimiter)` | No need to manage `StringBuilder` manually |
| Count / sum / average per group | `counting`, `summing...`, `averaging...` | Used as downstream of `groupingBy` |
| Count/min/max/sum/average of numeric property | `summarizingInt/Long/Double` | Single collector accumulating all statistics |
| Extremum of objects | `minBy(comparator)`, `maxBy(comparator)` | Returns `Optional<T>` |
| Map elements to a property before collecting | `mapping(mapper, downstream)` | Compose without writing a custom collector |
| Transform final collector result | `collectingAndThen(downstream, finisher)` | Finisher runs after collection completes |

The names in the table are APIs present in modern JDKs. Note **Java 8** scope: `Collectors.toList`, `toCollection`, `toMap`, `groupingBy`, `partitioningBy`, `mapping`, `collectingAndThen`, and `summarizingInt` all date back to Java 8. APIs introduced in newer versions are called out separately below.

### Clarity of the result contract

`Collectors.toList()` does not promise that the returned list is an `ArrayList` or mutable. If the result must be a mutable `ArrayList`, state it explicitly with `toCollection(ArrayList::new)`. If an **unmodifiable** list is needed, Java 10+ has `Collectors.toUnmodifiableList()`, and Java 16+ has `Stream.toList()`; `Stream.toList()` is a **stream terminal operation**, not a collector passed to `collect(...)`.

`Collectors.toSet()` does not promise element order. `HashSet`, `LinkedHashSet`, and `TreeSet` have different contracts; use `toCollection(...)` when ordering or a concrete type is part of the requirement. Similarly, with `groupingBy` or `toMap`, never assume the default `Map` has deterministic order unless the API promises it; pass `LinkedHashMap::new` or `TreeMap::new` when needed.

## 4. Transforming elements before collecting: `map` or `mapping`

If the entire stream needs transformation before collecting, `map(...)` is usually easiest to read:

```java
List<String> items = orders.stream()
    .map(Order::getItem)
    .collect(Collectors.toList());
```

Inside **grouping**, `mapping(...)` is particularly useful because each group is still determined from the original `Order` object, while the stored data is the `item` property:

```java
Map<String, List<String>> itemsByRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        LinkedHashMap::new,
        Collectors.mapping(Order::getItem, Collectors.toList())
    ));
```

If you need to deduplicate product names while preserving encounter order within each group:

```java
Map<String, LinkedHashSet<String>> uniqueItems = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        LinkedHashMap::new,
        Collectors.mapping(
            Order::getItem,
            Collectors.toCollection(LinkedHashSet::new)
        )
    ));
```

There is no need to write a custom collector managing a `HashMap`, `Set`, and insertion helpers. `groupingBy` handles grouping, `mapping` transforms the type, and `toCollection` determines the storage structure.

**Separate the two decisions:** `LinkedHashMap::new` determines the order of **group keys**; `LinkedHashSet::new` determines the order and uniqueness rules for **item names within each group**. A longer custom collector rarely expresses better semantics than this composition.

## 5. `groupingBy`, `partitioningBy`, and per-group aggregation

When objects belong to groups by a key such as region, department, or date, use `groupingBy`. For instance:

```java
Map<String, Integer> totalByRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        LinkedHashMap::new,
        Collectors.summingInt(Order::getAmount)
    ));
```

The result is `Map<String,Integer>`, **not `Map<String,List<Order>>`**: the `summingInt` downstream already computes the sum of amounts per group.

When splitting into just two groups based on a true/false condition, `partitioningBy` expresses intent more clearly than creating boolean keys in `groupingBy`:

```java
Map<Boolean, Long> orderCounts = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.getAmount() >= 100,
        Collectors.counting()
    ));
```

Both `true` and `false` keys are always present in the map returned by `partitioningBy`. One branch's value can be 0 when no elements match. Do not write a custom collector to maintain two counters for this purpose.

### When multiple statistics on one property are needed

`Collectors.summarizingInt(Order::getAmount)` returns `IntSummaryStatistics`, containing `count`, `sum`, `min`, `max`, and `average`:

```java
IntSummaryStatistics stats = orders.stream()
    .collect(Collectors.summarizingInt(Order::getAmount));

if (stats.getCount() > 0) {
    System.out.println(stats.getMin());
    System.out.println(stats.getMax());
}
```

For an empty source, `getCount() == 0`, while `getMin()`/`getMax()` hold the sentinel values `Integer.MAX_VALUE`/`Integer.MIN_VALUE`; therefore you must check count before interpreting extrema. `summarizingInt` retains **statistical numbers**, not the `Order` object with the extreme amount. If you need the largest **order**, see `maxBy(Comparator.comparingInt(Order::getAmount))`.

An `int` sum can overflow when totals grow large; consider `summingLong(...)` or a numeric type matching domain precision and range requirements. For currency, do not automatically assume `double` is right for exact decimal needs; use a monetary type/`BigDecimal` and explicitly designed rounding rules.

## 6. `toMap`: reusing a standard collector while defining duplicate-key behavior

A common bug is using `Collectors.toMap(keyMapper, valueMapper)` when multiple elements share a key. The two-argument overload throws `IllegalStateException` on duplicate keys. Instead of writing your own collector, provide a **merge function**:

```java
Map<String, Integer> highestAmountByItem = orders.stream()
    .collect(Collectors.toMap(
        Order::getItem,
        Order::getAmount,
        Integer::max,
        TreeMap::new
    ));
```

In this example, `Pen` appears twice with amounts 40 and 90. `Integer::max` retains 90. `TreeMap::new` sorts product names by key; do not assume the default `toMap` version provides any ordering.

A `mergeFunction` can add, take max, choose by priority, or merge values, as long as it **matches business rules**. For parallel execution, results must remain stable across splits and merges; the merge function should be associative. Choices like "take the last seen record" that depend on processing order must be carefully verified, especially on streams without encounter order.

`toMap` relies on `Map.merge` rules for collisions and is not suited for treating `null` values from `valueMapper` as valid collected values; avoid mappers returning `null`. When storing **multiple values** per key, `groupingBy(key, mapping(..., toList()))` is usually more idiomatic than forcing `List`s into a merge function.

## 7. Composing standard collectors instead of writing a custom finisher

`Collectors.collectingAndThen(downstream, finisher)` lets you transform the **final result** after collection. For example, requiring an unmodifiable list using Java 8 APIs:

```java
List<String> readOnlyItems = orders.stream()
    .collect(Collectors.mapping(
        Order::getItem,
        Collectors.collectingAndThen(
            Collectors.toList(),
            Collections::unmodifiableList
        )
    ));
```

`Collections.unmodifiableList(...)` returns a **view that forbids structural modification through the view** over the collected list. In the example, the intermediate list is created only by the collector and never leaked externally, making this a clean way to return a read-only result. However, **mutable element objects** do not become immutable simply by being placed inside an unmodifiable list.

Java 10+ provides dedicated collectors `Collectors.toUnmodifiableList()`, `toUnmodifiableSet()`, and `toUnmodifiableMap(...)` when their contracts and `null` restrictions match. Java 16+ provides `orders.stream().map(...).toList()` returning an unmodifiable `List`. Choose APIs based on your **target JDK version**, without assuming all newer APIs existed in Java 8.

### Combinators introduced after Java 8 that remain widely used today

| API | Since | When useful |
| --- | --- | --- |
| `Collectors.filtering(predicate, downstream)` | Java 9 | Keeps only matching elements **within each group**, still retaining encountered group keys |
| `Collectors.flatMapping(mapper, downstream)` | Java 9 | Each input object maps to 0..n elements for the downstream |
| `Collectors.toUnmodifiableList/Set/Map` | Java 10 | Need unmodifiable collections/maps with API-defined `null` handling |
| `Collectors.teeing(first, second, merger)` | Java 12 | Feeds the same input through **two collectors** and merges the two results |
| `Stream.toList()` | Java 16 | Builds an unmodifiable `List` directly from a stream; not itself a `Collector` |

An important subtlety with `filtering`: the two pipelines below are **not fully equivalent** when a group has no elements matching the condition:

```java
// Java 8+: groups with no matching elements disappear.
Map<String, Long> onlyLargeRegions = orders.stream()
    .filter(order -> order.getAmount() >= 100)
    .collect(Collectors.groupingBy(
        Order::getRegion, LinkedHashMap::new, Collectors.counting()));

// Java 9+: encountered groups remain present with count = 0.
Map<String, Long> largeInEachRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion, LinkedHashMap::new,
        Collectors.filtering(
            order -> order.getAmount() >= 100,
            Collectors.counting())));
```

With the data in section 9: `onlyLargeRegions` omits the `south` key; `largeInEachRegion` includes `south=0`. That is a real business difference; pick downstream filtering only when you need to retain groups that had input elements even if none passed the filter.

If you only need count/sum/min/max on an `int` property, `summarizingInt` is usually clearer than `teeing` or a custom collector. `teeing` shines when two results have **different types/contracts** and must be combined in one pass—such as collecting a filtered list alongside an aggregate metric—while keeping an eye on each downstream's memory footprint.

## 8. When should you **genuinely** write a custom collector?

Consider `Collector.of(...)` or implementing `Collector<T,A,R>` when **all** of the following hold:

1. The result requires a specialized accumulation rule **not accurately expressible** by standard collectors combined with `map`, `filter`, `flatMap`, or `collectingAndThen`.
2. A standard-collector approach would allocate unacceptable intermediate collections or require multiple passes **measured** to be a significant cost.
3. You can define a **dedicated accumulation container** and a way to merge two containers **that works across all stream splits**.
4. The team will test empty, single-element, duplicate, ordering, abnormal-data, and sequential/parallel equivalence cases if parallelism is supported.

Examples that may need customization: a specialized stateful windowed statistics algorithm, a multi-field business result with tightly coupled merge rules, or a custom accumulator with strictly bounded memory. Conversely, **"wanting to return a DTO with count, sum, min, and max" is not enough by itself to justify a custom collector**: you can collect with `summarizingInt` and map to the DTO at the end.

### Hidden costs when writing `Collector.of` yourself

Form with a finisher:

```java
Collector.of(
    supplier,    // creates a new accumulation container
    accumulator, // adds one element
    combiner,    // merges two accumulation containers
    finisher     // transforms accumulation container into result
)
```

This is a **descriptive signature skeleton**, not a standalone program; the names above must be functions/lambdas with matching types.

If you are tempted to pass a mutable `ArrayList` as identity to `Stream.reduce(identity, accumulator, combiner)` and mutate it inside the accumulator, be careful: `reduce` expects an associative value reduction, and **a shared mutated identity** can corrupt parallel results. Use `collect(Collectors.toCollection(ArrayList::new))` for list collection.

**Non-negotiable rules when designing a custom collector:**

- `supplier` must create a **new, independent** container. Never hold a shared list/map outside.
- `combiner` must preserve equivalent results between single-pass processing and split-and-merge processing. Merging must obey the identity and associativity laws of the `Collector` contract.
- `IDENTITY_FINISH` is valid only when the intermediate container **is itself the final result**, with no type/value transformation in the finisher.
- `CONCURRENT` may be declared only if the accumulator can be called concurrently on **the same** container safely.
- `UNORDERED` is valid only if the result does not depend on encounter order; never toggle this flag hoping to make a pipeline faster.
- Non-concurrent collectors can still be used with parallel streams because each partition accumulates separately and is **merged by combiner**; you do not need and should not share unsynchronized containers across threads.

Never write a custom collector just to replace a one-liner like `summingInt`, `joining`, `toMap`, or `groupingBy`. Without measured benefit or a specific functional requirement, standard implementations make code easier to read, review, and upgrade across JDK versions.

## 9. Complete Java program: solving a problem with standard collectors

Create file **`StandardCollectorsReuseDemo.java`** with the contents below. The program uses **APIs available since Java 8**, requires no external libraries, and compiles and runs on JDK 17+.

```java
import java.util.*;
import java.util.stream.*;

public class StandardCollectorsReuseDemo {
    static final class Order {
        private final String region;
        private final String item;
        private final int amount;

        Order(String region, String item, int amount) {
            this.region = region;
            this.item = item;
            this.amount = amount;
        }

        String getRegion() {
            return region;
        }

        String getItem() {
            return item;
        }

        int getAmount() {
            return amount;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
            new Order("north", "Book", 150),
            new Order("south", "Pen", 40),
            new Order("north", "Notebook", 70),
            new Order("south", "Pen", 90),
            new Order("west", "Bag", 200));

        Map<String, Long> counts = orders.stream().collect(
            Collectors.groupingBy(Order::getRegion,
                LinkedHashMap::new, Collectors.counting()));

        Map<String, Integer> totals = orders.stream().collect(
            Collectors.groupingBy(Order::getRegion,
                LinkedHashMap::new,
                Collectors.summingInt(Order::getAmount)));

        Map<String, LinkedHashSet<String>> uniqueItems = orders.stream()
            .collect(Collectors.groupingBy(
                Order::getRegion,
                LinkedHashMap::new,
                Collectors.mapping(Order::getItem,
                    Collectors.toCollection(LinkedHashSet::new))));

        Map<String, Integer> maxPriceByItem = orders.stream().collect(
            Collectors.toMap(Order::getItem, Order::getAmount,
                Integer::max, TreeMap::new));

        Map<Boolean, Long> large = orders.stream().collect(
            Collectors.partitioningBy(o -> o.getAmount() >= 100,
                Collectors.counting()));

        IntSummaryStatistics stats = orders.stream().collect(
            Collectors.summarizingInt(Order::getAmount));

        String joined = orders.stream().map(Order::getItem)
            .collect(Collectors.joining(" | "));

        List<String> readOnlyItems = orders.stream().collect(
            Collectors.mapping(Order::getItem,
                Collectors.collectingAndThen(
                    Collectors.toList(), Collections::unmodifiableList)));

        System.out.println("counts: " + counts);
        System.out.println("totals: " + totals);
        System.out.println("unique items: " + uniqueItems);
        System.out.println("max by item: " + maxPriceByItem);
        System.out.println("large/small: " +
            large.get(true) + "/" + large.get(false));
        System.out.println("count/min/max: " +
            stats.getCount() + "/" + stats.getMin() + "/" + stats.getMax());
        System.out.println("joined: " + joined);
        System.out.println("read-only items: " + readOnlyItems);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 StandardCollectorsReuseDemo.java
java StandardCollectorsReuseDemo
```

Expected output:

```text
counts: {north=2, south=2, west=1}
totals: {north=220, south=130, west=200}
unique items: {north=[Book, Notebook], south=[Pen], west=[Bag]}
max by item: {Bag=200, Book=150, Notebook=70, Pen=90}
large/small: 2/3
count/min/max: 5/40/200
joined: Book | Pen | Notebook | Pen | Bag
read-only items: [Book, Pen, Notebook, Pen, Bag]
```

Why is this program correct without writing `Collector.of`?

- `groupingBy + counting` counts orders per region; `LinkedHashMap` preserves the `north` → `south` → `west` key order from the `List` source during sequential processing.
- `groupingBy + summingInt` computes totals: `north=150+70=220`, `south=40+90=130`, `west=200`.
- `groupingBy + mapping + toCollection(LinkedHashSet::new)` turns each region's orders into a deduplicated set of item names preserving encounter order; `Pen` appears twice yet is stored once.
- `toMap + Integer::max + TreeMap::new` handles duplicate item name keys and sorts alphabetically.
- `partitioningBy + counting` counts two orders with amount >= 100 and three orders < 100.
- `summarizingInt` computes five elements, minimum amount 40, and maximum 200 in one collection pass.
- `joining` joins names with a delimiter; `collectingAndThen` provides a read-only list.
- Each `orders.stream()` creates **a new stream**, because a stream cannot be reused after a terminal operation. For large or single-pass data sources, consider designing a combined aggregation rather than running multiple passes as in this illustrative demo.

## 10. Common mistakes when choosing between standard and custom

| Mistake | Why it is wrong | How to handle it |
| --- | --- | --- |
| Writing `Collector.of` just to `count` or `sum` | Reimplements logic already provided by the library | `count()`, `counting()`, `summingInt/Long/Double` |
| Creating a mutable `ArrayList` as identity for `reduce` | Unsuitable for associative reduction, especially in parallel | `collect(toCollection(ArrayList::new))` |
| Assuming `toList()` guarantees a mutable `ArrayList` | API does not promise concrete type or mutability | `toCollection(ArrayList::new)` if a specific type is needed |
| Assuming `toSet()` always follows encounter order | `toSet` is an unordered collector | `toCollection(LinkedHashSet::new)` if order is needed |
| Using `toMap(k,v)` with duplicate keys | Can throw `IllegalStateException` | Specify a merge function or use `groupingBy` |
| Treating downstream `filtering` identically to stream `filter` before `groupingBy` | One retains empty/0 groups, the other may drop groups | Pick based on whether empty groups should remain |
| Using `summarizingInt` and reading min/max on an empty stream unchecked | Extrema are sentinels, not real data values | Check `getCount() > 0` |
| Writing a custom collector with a non-associative `combiner` | Results can differ between sequential and parallel runs | Prove/test identity and associativity |
| Setting `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` for speed | False characteristic declarations can corrupt results | Declare only genuinely guaranteed characteristics |
| Assuming `groupingBy` returns a key-sorted map | Default overload makes no such promise | Supply `TreeMap::new` or `LinkedHashMap::new` |
| Using Java 9/10/12/16 APIs in a project targeting Java 8 | Compilation fails because APIs do not exist in Java 8 | Check target JDK and pick compatible APIs |
| Counting, summing, or joining strings via `peek` side effects | Streams may optimize, reorder, or skip callbacks unexpectedly | Use standard terminal operations/collectors |

## 11. Reinforcement exercises

Given a list of orders with fields `customerId`, `region`, and `amount`. Choose the implementation before writing code:

1. **Count orders per region:** `groupingBy(Order::getRegion, counting())`.
2. **Collect distinct `customerId` values in encounter order per region:** `groupingBy(Order::getRegion, LinkedHashMap::new, mapping(Order::getCustomerId, toCollection(LinkedHashSet::new)))`, assuming `Order` has this getter.
3. **Total amount and min/max values in each region:** `groupingBy(Order::getRegion, summarizingInt(Order::getAmount))` and check `getCount()` for empty cases if needed.
4. **Count the two groups of orders >= 100 and < 100:** `partitioningBy(o -> o.getAmount() >= 100, counting())`.
5. **Sort region keys alphabetically:** use the three-argument overload `groupingBy(classifier, TreeMap::new, downstream)`.
6. **A specialized accumulation algorithm with no matching standard collector:** clearly specify the output, accumulation state, parallel merge rules, empty case, and invariants; only then evaluate `Collector.of(...)`.

The names `customerId` and `getCustomerId` in the exercises are hypothetical property examples, **not** members of the `Order` class in the runnable program in section 9.

**Design principle:** treat standard collectors as building blocks with clear contracts; compose them to solve grouping, transformation, and aggregation problems. When a requirement cannot be met accurately with those blocks, write a custom collector backed by verification of correctness and cost.

### Official documentation

- [`Collectors` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): standard collectors, downstreams, and introducing JDK versions for each API.
- [`Collector` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html): `supplier`, `accumulator`, `combiner`, `finisher`, identity/associativity, collector characteristics.
- [`Stream` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): terminal operations and `Stream.toList()`.
- [Java SE 27 Documentation](https://docs.oracle.com/en/java/javase/27/): current Java documentation set for further language and library reference.