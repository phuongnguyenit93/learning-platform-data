# Choosing `mapFactory` and key ordering when grouping data with Stream

When grouping a list with `Collectors.groupingBy(...)`, the result is usually a `Map<K, D>`: the **key** is the grouping criterion, and the **value** is each group's data or aggregated result. However, not every `Map` iterates its keys in the same order. If you need to display reports in the order groups appeared, alphabetically, or by priority order, choose the right **`mapFactory`** directly inside the collector.

The APIs in this lesson, including `Collectors.groupingBy`, `HashMap`, `LinkedHashMap`, `TreeMap`, `EnumMap`, and downstream collectors such as `toList`, `counting`, and `mapping`, remain supported in modern Java. Runnable code is written in Java 8 syntax and compiles/runs on JDK 17+.

## 1. A grouping result has two kinds of ordering

Suppose orders enter a stream in this region order:

```text
south, north, south, west, north, south
```

If grouped by `region`, there are three keys: `south`, `north`, `west`. However, the order of keys when iterating `result.keySet()` depends on the **created `Map` structure**:

- `LinkedHashMap` with standard insertion order: `[south, north, west]`.
- `TreeMap` with natural string order: `[north, south, west]`.
- `TreeMap` with reversed comparator: `[west, south, north]`.
- `HashMap`: **no iteration order guaranteed**. A single run may print an incidental order, yet an application must never rely on it.

At the same time, **element ordering inside each group** is a separate concern. For instance, a group's `List<Order>` may preserve encounter order of the orders while the `Map` keys are sorted by `TreeMap`. Changing `mapFactory` does not automatically sort those `List`s.

## 2. Signature of `groupingBy` with `mapFactory`

Java provides several overloads of `groupingBy`. To control the result `Map` type, use the **three-parameter** overload:

```java
Collectors.groupingBy(classifier, mapFactory, downstream)
```

Meaning:

| Parameter | Role | Example |
| --- | --- | --- |
| `classifier` | Maps each element `T` to a group key `K` | `Order::getRegion` |
| `mapFactory` | Creates a **new, empty** `Map<K,D>`, determining structure and key iteration order | `LinkedHashMap::new`, `TreeMap::new` |
| `downstream` | Collects elements sharing a key into a value `D` | `Collectors.toList()`, `Collectors.counting()` |

Generic signature (API annotations omitted):

```java
public static <T, K, D, A, M extends Map<K, D>>
Collector<T, ?, M> groupingBy(
    Function<? super T, ? extends K> classifier,
    Supplier<M> mapFactory,
    Collector<? super T, A, D> downstream)
```

From this, an expression like the following can be read as:

```java
Map<String, Long> counts = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,       // each Order -> String key
        TreeMap::new,           // keys sorted in String order
        Collectors.counting()   // each key -> Long count
    ));
```

`Order` is defined in the complete program in Section 9. The above is an **illustrative snippet** assuming the `orders` variable exists.

There is **no** `groupingBy(classifier, mapFactory)` overload. The two-parameter overload accepts `classifier` and `downstream`. Therefore, to specify a factory while still collecting a `List` per group, write all three parameters:

```java
Map<String, List<Order>> grouped = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

## 3. Choosing `HashMap`, `LinkedHashMap`, or `TreeMap`

| Need | `mapFactory` | Key order | Typical cost |
| --- | --- | --- | --- |
| Only look up groups by key; order does not matter | `HashMap::new` | Not guaranteed | Average lookup/insert near `O(1)` |
| Display groups in **first-appearance** key order | `LinkedHashMap::new` | Insertion order | Average lookup/insert near `O(1)`; extra memory for links |
| Sort groups by natural key order | `TreeMap::new` | Ascending natural order | Lookup/insert typically `O(log k)` for `k` distinct keys |
| Sort groups by a custom comparator | `() -> new TreeMap<>(comparator)` | Per comparator | Tree comparison cost, typically `O(log k)` |
| Key is a fixed enum | `() -> new EnumMap<>(Status.class)` | Enum declaration order | Specialized enum structure, compact and fast |

Complexity figures reflect general trends, not absolute timing guarantees. Choosing the right `Map` type is first about **satisfying the business contract for ordering**, and only then evaluating performance with real data.

### `HashMap`: when ordering is not required

```java
Map<String, List<Order>> groups = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        HashMap::new,
        Collectors.toList()
    ));
```

`HashMap` fits when subsequent code mainly calls `groups.get("south")`, `containsKey`, or iterates all groups **without needing a fixed order**.

With the short form `Collectors.groupingBy(Order::getRegion)`, the API documentation **does not guarantee** the `Map` type, mutability, or key ordering. Even though current JDKs often use `HashMap` in some overloads, do not treat that implementation detail as an application contract.

### `LinkedHashMap`: first-seen keys come first

```java
Map<String, List<Order>> firstSeen = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

With an input `List` processed by a **sequential** `stream()`, the first key inserted into `LinkedHashMap` comes first. Subsequent orders for the same region accumulate into the existing group without moving that key's position:

```text
south, north, south, west, north, south
→ keySet(): [south, north, west]
```

`LinkedHashMap::new` uses **insertion order**. `LinkedHashMap` also supports **access order** via a special constructor, but that configuration is not what `LinkedHashMap::new` uses; accessing keys in an access-order map can alter order. For grouping by first-appearance order, use the default factory shown above.

Note: if the source is a `Set` lacking deterministic encounter order, using `LinkedHashMap` **cannot recreate the original input order**. For predictable results, choose an ordered source or sort data before grouping. For grouping requiring first-encounter key order, the example and rule above assume a **sequential, ordered** stream.

### `TreeMap`: keys always follow comparison order

```java
Map<String, Long> counts = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        TreeMap::new,
        Collectors.counting()
    ));
```

With `String` keys, `TreeMap::new` uses natural ordering; `counts.keySet()` is `[north, south, west]`. This fits reports that need groups sorted by name.

To display in descending order, use a **factory with a comparator**:

```java
Map<String, Integer> totalsDescending = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        () -> new TreeMap<>(Comparator.reverseOrder()),
        Collectors.summingInt(Order::getAmount)
    ));
```

Here keys iterate `west` → `south` → `north`. `TreeMap` sorts the **keys** itself, so there is no need to prepend `sorted()` just to order keys.

**The comparator also decides which keys are treated as the same group in `TreeMap`.** For instance, if you create `new TreeMap<>(String.CASE_INSENSITIVE_ORDER)`, keys `"Java"` and `"java"` are considered equal by the comparator and will be merged into a single map entry. When a comparator is inconsistent with `equals`, `TreeMap`'s key semantics differ from `HashMap`/`LinkedHashMap`. Use a case-insensitive, normalizing, or length-based comparator only when grouping specifically intends that equivalence relation.

For keys without natural ordering—such as a custom class not implementing `Comparable`—`TreeMap::new` can throw `ClassCastException`. Provide an appropriate comparator in the factory. `TreeMap` using natural ordering also rejects `null` keys.

## 4. `EnumMap` when the group key is an enum

If keys can only be values of a fixed enum (such as order status), `EnumMap` expresses the key domain and iterates in **the declaration order of the enum constants**.

```java
enum Status { NEW, PROCESSING, DONE }

Map<Status, Long> countsByStatus =
    Arrays.asList(Status.DONE, Status.NEW, Status.DONE)
        .stream()
        .collect(Collectors.groupingBy(
            Function.identity(),
            () -> new EnumMap<>(Status.class),
            Collectors.counting()
        ));

System.out.println(countsByStatus); // {NEW=1, DONE=2}
```

`EnumMap` needs to know the **enum class** at creation time, so the right factory is `() -> new EnumMap<>(Status.class)`, not a zero-argument `EnumMap::new`. The ordering `NEW` before `DONE` comes from **declaration order**, not stream appearance order.

Use `EnumMap` only when the key is genuinely an enum. `EnumMap` does not accept `null` keys and does not work for arbitrary string or numeric keys.

## 5. Key order and per-group element storage are two independent decisions

Consider the expression:

```java
Map<String, List<Order>> byRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        TreeMap::new,
        Collectors.toList()
    ));
```

`TreeMap::new` sorts **the region keys** alphabetically. Meanwhile `Collectors.toList()` dictates that each group stores a **list of `Order`s**; it does not mean orders within each group are sorted by amount.

You can swap the downstream while **keeping the same mapFactory**:

| Downstream | Value per key | Meaning |
| --- | --- | --- |
| `Collectors.toList()` | `List<Order>` | Store all orders belonging to the group |
| `Collectors.counting()` | `Long` | Count orders in the group |
| `Collectors.summingInt(Order::getAmount)` | `Integer` | Sum integer amounts in the group |
| `Collectors.mapping(Order::getItem, Collectors.toSet())` | `Set<String>` | Unique item names, no iteration order guaranteed |
| `Collectors.mapping(Order::getItem, Collectors.toCollection(LinkedHashSet::new))` | `LinkedHashSet<String>` | Unique item names, preserving encounter order within each group on a sequential ordered stream |

Example wanting both **first-appearance group order** and **unique item names in first-seen order within each group**:

```java
Map<String, LinkedHashSet<String>> itemsByRegion =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::getRegion,
            LinkedHashMap::new,
            Collectors.mapping(
                Order::getItem,
                Collectors.toCollection(LinkedHashSet::new)
            )
        ));
```

Result with the data in Section 9:

```text
{south=[Pen, Pencil], north=[Book, Paper], west=[Bag]}
```

Note that `Collectors.toList()` guarantees neither the `List` type nor mutability under the API contract. If a concrete `ArrayList` is needed for subsequent modification, use downstream `Collectors.toCollection(ArrayList::new)`.

### What if you want to sort elements **inside each group**?

You can sort records by amount **before grouping**:

```java
Map<String, List<Order>> byRegionAndAmount = orders.stream()
    .sorted(Comparator.comparingInt(Order::getAmount))
    .collect(Collectors.groupingBy(
        Order::getRegion,
        TreeMap::new,
        Collectors.toList()
    ));
```

Here:

1. `sorted` orders **all stream elements** by ascending `amount`.
2. `TreeMap` orders **group keys** by region name.
3. `toList` receives each group's elements in post-`sorted` order in a sequential pipeline with encounter order.

Do not use `LinkedHashMap` hoping it will sort elements inside each `List`. The `Map` and the downstream collector address **two separate requirements**.

## 6. Understanding inputs and grouping keys

### Duplicate keys are the point of `groupingBy`

All elements sharing the same grouping key are accumulated into one group value. This is not `Map.put` "overwriting" old data. For example, three orders with region `south` are all collected by `toList`, while `counting` returns `3`.

`groupingBy` identifies keys according to the rules of the target `Map`:

- `HashMap` / `LinkedHashMap`: keys are matched via `hashCode`/`equals`.
- `TreeMap`: keys are matched via comparator or natural ordering, where `compare(a,b) == 0` means the same key to the map.
- `EnumMap`: keys are enum constants of the specified enum type.

Do not use key objects whose mutable state affects `hashCode`, `equals`, or comparator after insertion into the map. Doing so can break lookup, grouping, or structural integrity unpredictably.

### Classifier returning `null`: not treated as a valid group

In current Java releases, `Collectors.groupingBy` requires classifier-generated keys to be **non-null**; if the classifier returns `null`, collection can throw `NullPointerException`, even if you chose a map type that natively permits `null` keys. Do not expect `HashMap::new` to bypass this.

If business data has missing region values, define an explicit rule:

```java
Map<String, Long> countsByRegion = orders.stream()
    .collect(Collectors.groupingBy(
        order -> order.getRegion() == null
            ? "UNKNOWN"
            : order.getRegion(),
        LinkedHashMap::new,
        Collectors.counting()
    ));
```

Or filter out invalid records before grouping if required. Do not automatically replace missing data with an arbitrary string in production without defining business meaning and checking for collisions with real keys.

### `mapFactory` must return a **new, empty** map

The `Supplier<M>` passed to the collector may be invoked multiple times, especially when collecting a parallel stream. Do not reuse a pre-created shared map as the factory:

```java
Map<String, List<Order>> shared = new LinkedHashMap<>();

// Invalid supplier: returns the exact same object on every call.
// Collectors.groupingBy(Order::getRegion, () -> shared, Collectors.toList())
```

The right way is `LinkedHashMap::new` or `() -> new TreeMap<>(comparator)`, each call creating **a fresh, empty, independent instance**. A factory is not the place for pre-populated default entries or side effects.

## 7. What if `parallelStream()` is used?

By API contract, `Collectors.groupingBy` is a **non-concurrent** collector. With a parallel stream, the framework may create multiple partial maps and invoke a **combiner** to merge them. Choosing `LinkedHashMap` or `TreeMap` does not make the collector concurrent, nor does it make the resulting maps safe for subsequent concurrent writes from multiple threads.

If **first-appearance key order** on an ordered source is needed, the clear, easily verifiable choice is a **sequential** `stream()` and `LinkedHashMap::new`. Do not rely on scheduling details or partial-map merging behavior in parallel execution to infer first-appearance order.

When you genuinely need to reduce group-merging overhead in a parallel pipeline and **do not need to preserve encounter order**, Java provides `Collectors.groupingByConcurrent(...)`. This collector is **concurrent and unordered** and uses `ConcurrentMap`; the factory overload requires a supplier creating a `ConcurrentMap` (it does not accept `LinkedHashMap::new`). Example:

```java
ConcurrentMap<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Order::getRegion,
        Collectors.counting()
    ));
```

You must import `java.util.concurrent.ConcurrentMap` for this snippet. Do not treat `counts.keySet()` order or element order within each group of `groupingByConcurrent` as encounter order. Parallel execution is worth considering only if dataset size and computation are large enough, verified by proper benchmarking.

## 8. Which map factory fits which scenario?

| Reporting / post-grouping requirement | Suggestion |
| --- | --- |
| Just look up counts by group code; print order irrelevant | `groupingBy(key, HashMap::new, counting())` |
| Output JSON / UI in first-appearance key order of input data | `groupingBy(key, LinkedHashMap::new, downstream)` on an ordered sequential stream |
| Display group catalog A–Z | `groupingBy(key, TreeMap::new, downstream)` |
| Display group catalog Z–A | `groupingBy(key, () -> new TreeMap<>(Comparator.reverseOrder()), downstream)` |
| Enum keys needing stable enum order | `groupingBy(key, () -> new EnumMap<>(Status.class), downstream)` |
| Want to change how values inside each group are stored | Keep `mapFactory`; change `downstream` |
| Need ordering of elements inside each group's list | Apply appropriate `sorted`, or use an ordering downstream/operation |
| Need parallel grouping without encounter-order requirement | Consider `groupingByConcurrent` and measure performance |

For JSON output or UI consumption, **member order of a JSON object should not be assumed as a default display contract across every consumer**. If consumers explicitly require an order, output a list of groups with explicit key, value, and position fields rather than relying solely on serializer map-order preservation.

## 9. Complete, runnable Java program

Create the file **`GroupingMapFactoryDemo.java`** below. The program uses the Java 8 Stream API, runs on JDK 17+, and demonstrates the results of different map factories.

```java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class GroupingMapFactoryDemo {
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

    enum Status { NEW, PROCESSING, DONE }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("south", "Pen", 120),
                new Order("north", "Book", 200),
                new Order("south", "Pencil", 80),
                new Order("west", "Bag", 500),
                new Order("north", "Paper", 40),
                new Order("south", "Pen", 160));

        Map<String, List<Order>> firstSeen = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::getRegion,
                        LinkedHashMap::new,
                        Collectors.toList()));

        Map<String, Long> counts = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::getRegion,
                        TreeMap::new,
                        Collectors.counting()));

        Map<String, Integer> descendingTotals = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::getRegion,
                        () -> new TreeMap<>(Comparator.reverseOrder()),
                        Collectors.summingInt(Order::getAmount)));

        Map<String, LinkedHashSet<String>> items = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::getRegion,
                        LinkedHashMap::new,
                        Collectors.mapping(
                                Order::getItem,
                                Collectors.toCollection(LinkedHashSet::new))));

        Map<String, Long> unorderedCounts = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::getRegion,
                        Collectors.counting()));

        System.out.println("First seen keys: " + firstSeen.keySet());
        System.out.println("Sorted counts: " + counts);
        System.out.println("Descending totals: " + descendingTotals);
        System.out.println("Items by region: " + items);
        System.out.println("Default south count: " + unorderedCounts.get("south"));

        Map<Status, Long> statusCounts =
                Arrays.asList(Status.DONE, Status.NEW, Status.DONE)
                    .stream()
                    .collect(Collectors.groupingBy(
                            Function.identity(),
                            () -> new EnumMap<>(Status.class),
                            Collectors.counting()));

        System.out.println("EnumMap counts: " + statusCounts);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 GroupingMapFactoryDemo.java
java GroupingMapFactoryDemo
```

Standard output:

```text
First seen keys: [south, north, west]
Sorted counts: {north=2, south=3, west=1}
Descending totals: {west=500, south=360, north=240}
Items by region: {south=[Pen, Pencil], north=[Book, Paper], west=[Bag]}
Default south count: 3
EnumMap counts: {NEW=1, DONE=2}
```

Explanation:

- There are three region keys in first-seen order: `south`, `north`, `west`.
- `TreeMap::new` puts keys in A–Z order and `counting()` gives counts `north=2`, `south=3`, `west=1`.
- `TreeMap` with reversed comparator plus `summingInt` gives totals `west=500`, `south=360` (120 + 80 + 160), `north=240` (200 + 40).
- `LinkedHashSet` in the downstream removes the duplicate `Pen` item in group `south` while keeping `Pen` before `Pencil`.
- The example using the overload without a map factory **accesses only one specific key**; it does not print the whole `Map` lest readers assume default ordering is stable.
- `EnumMap` displays `NEW` before `DONE` per enum declaration, even though `DONE` appeared first in the data.

Each call to `orders.stream()` creates **a new stream**; a stream already consumed by `collect` cannot have another terminal operation called on it.

## 10. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Seeing `groupingBy(key)` print in order locally and treating it as a contract | Order can change across data, environments, or versions | Specify `LinkedHashMap` or `TreeMap` when order matters |
| Calling `groupingBy(key, LinkedHashMap::new)` | No such overload exists | Use the three-parameter form `groupingBy(key, LinkedHashMap::new, downstream)` |
| Choosing `TreeMap` when wanting first-seen order | Keys are sorted by comparator instead | Use `LinkedHashMap` if insertion order is needed |
| Using a comparator comparing only key length and expecting distinct strings to stay separate | `TreeMap` treats keys with `compare == 0` as the same key | Design a comparator identifying keys per business logic |
| Using a `HashSet` source and expecting `LinkedHashMap` to recover original input order | Source stream lacks that encounter order | Use an ordered source or sort first |
| Changing only `mapFactory` to sort elements inside groups | Factory controls only map keys | Sort input elements or customize the downstream |
| Using a supplier returning the same existing map instance | Collector may create partial results, causing mixed data and errors in parallel | Factory must create a fresh, empty map |
| Letting classifier return `null` | `groupingBy` rejects `null` keys | Filter, sanitize, or assign missing groups per clear business rules |
| Using `groupingByConcurrent` and expecting first-appearance order | Collector is unordered and concurrent | Use sequential `groupingBy` with `LinkedHashMap` when ordering is required |
| Assuming the result `Map` is mutable from every `groupingBy` overload | Default overloads make no API mutability guarantee | Specify an appropriate `mapFactory` when a concrete implementation is needed; avoid mutating shared maps arbitrarily |

## 11. Self-check

Given ordered sequential data:

```java
List<String> labels = Arrays.asList("blue", "red", "blue", "green", "red");
```

Predict `keySet()` and values before running:

1. `groupingBy(Function.identity(), LinkedHashMap::new, counting())` → **keys `[blue, red, green]`**, counts `blue=2`, `red=2`, `green=1`.
2. `groupingBy(Function.identity(), TreeMap::new, counting())` → **keys `[blue, green, red]`**, same counts.
3. `groupingBy(Function.identity(), () -> new TreeMap<>(Comparator.reverseOrder()), toList())` → **keys `[red, green, blue]`**, each value a `List<String>` containing occurrences of that label.

**Takeaway:** choose key ordering according to output requirements (`HashMap` unordered, `LinkedHashMap` insertion order, `TreeMap` comparison order, `EnumMap` enum order), then choose `downstream` for the data wanted in each group. The two choices work together and do not substitute for one another.

### Official, still-applicable API documentation

- [`Collectors.groupingBy` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): overloads, `mapFactory`, and downstream collectors.
- [`LinkedHashMap` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LinkedHashMap.html): insertion order and access order.
- [`TreeMap` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeMap.html): comparator-based key order and equality comparison.
- [`HashMap` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/HashMap.html): no key iteration order guaranteed.
- [`EnumMap` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumMap.html): enum declaration order.
- [`Collectors.groupingByConcurrent` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): concurrent and unordered mechanics for parallel grouping.
