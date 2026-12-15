# Multi-level grouping with Java Stream

## 1. The problem and desired result

**Multi-level grouping** means organizing the same set of elements by **multiple criteria in sequence**: first grouping by a level-1 key, then further partitioning each group by a level-2 key, level-3 key, and so on. For example, in a sales system:

- Level 1: sales region (`region`).
- Level 2: product category (`category`).
- Leaf data per group: product list, order count, total amount, or other statistics.

Instead of just `Map<Region, List<Order>>`, we can obtain:

```text
North
  Books
    Java, Spring
  Office
    Pen
South
  Books
    SQL, Java
  Office
    Notebook
```

In Java, a two-level nested representation is typically:

```java
Map<String, Map<String, List<Order>>>
```

Here, the outer `Map` stores level-1 keys; each of its values is a level-2 `Map`; `List<Order>` sits at the leaves. If you only need element counts at the leaves, the result type is `Map<String, Map<String, Long>>`.

**Primary tools:** `Stream.collect(...)` and the collectors `Collectors.groupingBy(...)`, `counting()`, `mapping()`, and `summingLong()`. They were introduced alongside Streams in Java 8 and continue to be used in current JDKs. This lesson presents baseline examples running on Java 8+, along with newer options annotated with their minimum required version where applicable.

## 2. Core idea: one `groupingBy` inside another `groupingBy`

Two-level formula:

```java
stream.collect(
    Collectors.groupingBy(
        item -> keyLevel1,
        Collectors.groupingBy(
            item -> keyLevel2,
            Collectors.toList()
        )
    )
);
```

This is a **syntax template using `item`/`keyLevel1`/`keyLevel2` as placeholders**, not a standalone program. In a real program, both classifiers must return concrete keys from each element.

The outer `groupingBy` determines the level-1 key; the inner collector is the **downstream collector** and processes only elements belonging to each level-1 group. Replacing `toList()` with `counting()`, `summingLong(...)`, or another collector changes **leaf values** without changing the grouping key hierarchy.

There are three useful overloads of `Collectors.groupingBy`:

| Form | Role |
| --- | --- |
| `groupingBy(classifier)` | Creates `Map<K, List<T>>`, storing original elements in each group |
| `groupingBy(classifier, downstream)` | Creates `Map<K, D>`, processing each group with the `downstream` collector |
| `groupingBy(classifier, mapFactory, downstream)` | Same as the two-argument form, but specifies how the `Map` at that level is created |

Components:

- **`classifier`:** function mapping an element `T` to a key `K`; for example `order -> order.region`.
- **`downstream`:** aggregation applied to elements sharing the same key; it can itself be another `groupingBy`.
- **`mapFactory`:** supplier creating an empty map of the desired type, such as `TreeMap::new` when sorted keys are wanted.
- **`D`:** value aggregated by the downstream; it can be `List<T>`, `Long`, `Double`, `Map<K2, D2>`, or another type.

Read the nested expression from **outside in** for the order of grouping criteria; read the end from **inside out** to see how data at each leaf is collected.

## 3. Complete example: grouping region → category → product name

Save as `GroupTwoLevels.java`. Each order has a region, category, and product name; both levels use `TreeMap` so keys print in deterministic order.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupTwoLevels {
    static final class Order {
        final String region;
        final String category;
        final String product;

        Order(String region, String category, String product) {
            this.region = region;
            this.category = category;
            this.product = product;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("North", "Books", "Java"),
                new Order("South", "Books", "SQL"),
                new Order("North", "Office", "Pen"),
                new Order("North", "Books", "Spring"),
                new Order("South", "Office", "Notebook"),
                new Order("South", "Books", "Java")
        );

        Map<String, Map<String, List<String>>> grouped =
                orders.stream().collect(
                        Collectors.groupingBy(
                                order -> order.region,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        order -> order.category,
                                        TreeMap::new,
                                        Collectors.mapping(
                                                order -> order.product,
                                                Collectors.toList()
                                        )
                                )
                        )
                );

        grouped.forEach((region, categories) -> {
            System.out.println(region + ":");
            categories.forEach((category, products) ->
                    System.out.println("  " + category + " -> " + products));
        });
    }
}
```

Compile and run:

```bash
javac GroupTwoLevels.java
java GroupTwoLevels
```

Stdout:

```text
North:
  Books -> [Java, Spring]
  Office -> [Pen]
South:
  Books -> [SQL, Java]
  Office -> [Notebook]
```

Pipeline explanation:

1. `orders.stream()` creates a Stream of `Order`s.
2. `groupingBy(order -> order.region, ...)` splits all orders into `North`/`South` groups.
3. For **each region**, the downstream `groupingBy(order -> order.category, ...)` further splits into `Books`/`Office`.
4. `mapping(order -> order.product, toList())` does not store whole `Order`s at the leaves; it extracts only `product` and creates a list of strings.
5. `TreeMap::new` at **both levels** ensures loops print group keys in sorted order; `toList()` preserves the encounter order of elements from the ordered stream within each group.

Two products with the same name, such as `Java` in two different regions, still belong to two separate groups. If a name repeats **within the same group** and you want deduplication, you can replace `toList()` with `toSet()`, though `Set` element order is not guaranteed by default.

## 4. Data types, map layers, and costs

Structure of the example:

```text
Map<String, Map<String, List<String>>>
│           │            └── leaf data: product names
│           └── level-2 key: category
└── level-1 key: region
```

The same source Stream can produce many different result shapes:

| Structure | Meaning |
| --- | --- |
| `Map<String, Map<String, List<Order>>>` | Retain complete orders in each group |
| `Map<String, Map<String, List<String>>>` | Retain only the string property of interest |
| `Map<String, Map<String, Long>>` | Count elements in each key pair |
| `Map<String, Map<String, LongSummaryStatistics>>` | Count, sum, min, max, and average statistics for a `long` value |
| `Map<String, Map<String, Map<String, Long>>>` | Three key levels, leaf value is a count |

Values in the `Map` **need not be lists**. You can compute aggregated results right during grouping, saving the overhead of holding every element only to iterate through each list later.

`groupingBy` does not create a cell for every conceivable key combination: it creates groups only for keys actually present in the input data. If there are no `North/Clothing` orders, that key pair is absent rather than appearing with an empty list or `0`. This is critical when interpreting reports with blank cells.

## 5. Two-level counting and summing

In practice, users often want **metrics for each group** instead of a list of orders. The next example computes two tables: order counts and total order amounts by region → category.

Save as `GroupCountsAndTotals.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupCountsAndTotals {
    static final class Order {
        final String region;
        final String category;
        final long amount;

        Order(String region, String category, long amount) {
            this.region = region;
            this.category = category;
            this.amount = amount;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("North", "Books", 120),
                new Order("South", "Books", 80),
                new Order("North", "Office", 20),
                new Order("North", "Books", 150),
                new Order("South", "Office", 30),
                new Order("South", "Books", 200)
        );

        Map<String, Map<String, Long>> counts =
                orders.stream().collect(
                        Collectors.groupingBy(
                                order -> order.region,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        order -> order.category,
                                        TreeMap::new,
                                        Collectors.counting()
                                )
                        )
                );

        Map<String, Map<String, Long>> totals =
                orders.stream().collect(
                        Collectors.groupingBy(
                                order -> order.region,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        order -> order.category,
                                        TreeMap::new,
                                        Collectors.summingLong(order -> order.amount)
                                )
                        )
                );

        System.out.println("counts = " + counts);
        System.out.println("totals = " + totals);
    }
}
```

```bash
javac GroupCountsAndTotals.java
java GroupCountsAndTotals
```

```text
counts = {North={Books=2, Office=1}, South={Books=2, Office=1}}
totals = {North={Books=270, Office=20}, South={Books=280, Office=30}}
```

`counting()` produces `Long`, not `Integer`. `summingLong(...)` sums `long` values and returns `Long` per group. In the example, each `Order` has an integer `amount` property; in real decimal-currency systems, consider `BigDecimal` and downstream `reducing(BigDecimal.ZERO, Order::getAmount, BigDecimal::add)` to avoid `double` rounding errors. For very large datasets, also check `long` bounds and choose a type with sufficient width.

Calling `orders.stream()` twice is intentional: once a terminal operation runs on a `Stream`, that `Stream` object cannot be consumed again. If multiple metrics are needed from the same data with optimal performance, a combined downstream collector or dedicated statistics object can be used, though complexity should only be added when needed.

## 6. Three-level grouping

When there is an additional criterion, nest another `groupingBy` **inside** the second-level collector:

```java
groupingBy(key1, groupingBy(key2, groupingBy(key3, counting())))
```

*The line above only illustrates structure; `key1`/`key2`/`key3` must be replaced with real classifiers.*

Example table of ticket counts by region → system component → status. Save as `GroupThreeLevels.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupThreeLevels {
    static final class Ticket {
        final String region;
        final String component;
        final String status;

        Ticket(String region, String component, String status) {
            this.region = region;
            this.component = component;
            this.status = status;
        }
    }

    public static void main(String[] args) {
        List<Ticket> tickets = Arrays.asList(
                new Ticket("North", "API", "Open"),
                new Ticket("North", "API", "Done"),
                new Ticket("North", "UI", "Open"),
                new Ticket("South", "API", "Open"),
                new Ticket("South", "API", "Open")
        );

        Map<String, Map<String, Map<String, Long>>> counts =
                tickets.stream().collect(
                        Collectors.groupingBy(
                                t -> t.region,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        t -> t.component,
                                        TreeMap::new,
                                        Collectors.groupingBy(
                                                t -> t.status,
                                                TreeMap::new,
                                                Collectors.counting()
                                        )
                                )
                        )
                );

        System.out.println(counts);
    }
}
```

```bash
javac GroupThreeLevels.java
java GroupThreeLevels
```

```text
{North={API={Done=1, Open=1}, UI={Open=1}}, South={API={Open=2}}}
```

Note: `Map<String, Map<String, Map<String, Long>>>` has three distinct key levels even though all three happen to be `String`. If a level is missing in the type declaration, the compiler will reject the inferred collector type. In real systems, use clear variable/type names (or `record`/DTO result types) to avoid excessive hard-to-read `<...>` angle brackets.

## 7. Leaf-level downstream collectors: changing group contents

At each level, `groupingBy` is responsible for **choosing the key**; the final downstream determines **what result is kept**. All collectors below remain in active use:

| Downstream | Leaf data | When to use |
| --- | --- | --- |
| `toList()` | `List<T>` | Keep elements (including duplicates) |
| `toSet()` | `Set<T>` | Deduplicate according to `equals`/`hashCode` |
| `counting()` | `Long` | Count elements |
| `summingInt(...)`, `summingLong(...)` | `Integer`, `Long` | Sum a numeric property |
| `averagingDouble(...)` | `Double` | Average a numeric property |
| `summarizingLong(...)` | `LongSummaryStatistics` | Count, sum, min, max, average |
| `mapping(mapper, downstream)` | Determined by inner collector | Transform before collecting at the leaf |
| `maxBy(comparator)`, `minBy(comparator)` | `Optional<T>` | Get extreme element, handling missing data |
| `joining(delimiter)` | `String` | Concatenate string elements |
| `collectingAndThen(downstream, finisher)` | Type after `finisher` | Post-process each group's result |

For example, if you only need product names, use:

```java
Collectors.mapping(order -> order.product, Collectors.toList())
```

If you need an **explicitly modifiable** list, you can use:

```java
Collectors.mapping(order -> order.product,
        Collectors.toCollection(java.util.ArrayList::new))
```

If you want the resulting per-group list to be **unmodifiable**, Java 8 has:

```java
Collectors.mapping(order -> order.product,
        Collectors.collectingAndThen(
                Collectors.toList(),
                java.util.Collections::unmodifiableList))
```

These are **collector expression fragments**, not standalone Java programs. Here `unmodifiableList` only makes *the leaf list view* unmodifiable; the outer `Map`s remain mutable. Do not mistake this for "making the entire nested structure immutable."

In JDK 10+, there is also `Collectors.toUnmodifiableList()`; JDK 16+ adds `Stream.toList()`, but `Stream.toList()` is a **terminal operation on an entire Stream**, not a `Collector` that can be passed directly as a downstream. If writing a module that must compile on Java 8, use the Java 8–compatible APIs illustrated above.

## 8. Filtering before grouping vs. filtering inside groups

An easily overlooked detail: filtering before `groupingBy` can cause the entire group key to disappear; whereas the downstream `Collectors.filtering(...)` (introduced in **Java 9**, still used in current JDKs) can keep a key for a group that occurred with a count of `0`.

Java 17+ example, save as `GroupFilteringDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupFilteringDemo {
    record Order(String region, long amount) {}

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("North", 50),
                new Order("South", 200)
        );

        Map<String, Long> filterBefore = orders.stream()
                .filter(o -> o.amount() >= 100)
                .collect(Collectors.groupingBy(
                        Order::region, TreeMap::new, Collectors.counting()));

        Map<String, Long> filterInside = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.filtering(
                                o -> o.amount() >= 100,
                                Collectors.counting())));

        System.out.println("before = " + filterBefore);
        System.out.println("inside = " + filterInside);
    }
}
```

```bash
javac GroupFilteringDemo.java
java GroupFilteringDemo
```

```text
before = {South=1}
inside = {North=0, South=1}
```

Explanation: `filterBefore` discards the `North` order **before group creation**, so there is no `North` key. `filterInside` creates groups by region from the original elements and the downstream checks the condition; the `North` group remains present with `counting() = 0`.

When doing **multi-level grouping**, you can also place `filtering(...)` inside `groupingBy` at whichever level corresponds to the keys you want to retain. However, a key pair that never appeared in the source data will **not** be created just because `filtering` is used. On Java 8, you must filter before the pipeline or write a custom collector/post-processing if exact empty-group retention is needed.

## 9. Ordering: key sorting vs. element order at the leaves

There are three kinds of ordering not to confuse:

1. **Key order of level-1, level-2, ... maps:** by default `groupingBy(classifier)` does not promise `HashMap`, `TreeMap`, or any specific `Map` type; therefore do not rely on map print order. Choose `TreeMap::new` when keys should be sorted naturally or via a comparator; choose `LinkedHashMap::new` to preserve insertion order during sequential execution when needed.
2. **Encounter order of the source Stream:** `List.stream()` and `Stream.of(...)` have encounter order. `Collectors.toList()` under `groupingBy` respects per-group element order for an ordered stream when using an ordered collector.
3. **Execution order when parallel:** branches may execute in different orders, which does not mean the final result order of an ordered collector is altered.

If you need to sort **values inside a group** by a property, use `sorted(...)` before `collect(...)` on an ordered Stream or use an explicit sorting collector/post-processing step. Simply using `TreeMap` at the group level does **not** sort the leaf `List`.

Note on `TreeMap`: keys must be comparable or supplied with a valid comparator. If grouping by large codes or complex structures, consider normalized keys and an appropriate comparator. If you want first-appearance order in an event sequence, `LinkedHashMap` is usually clearer than `HashMap`.

## 10. Alternative: composite keys instead of deeply nested maps

When you only need to group by **a pair of keys**, `Map<Key, Result>` is sometimes easier to query and pass across application layers than `Map<K1, Map<K2, Result>>`. Both designs serve different consumption patterns:

- **Nested map** fits when the UI reads "region → category → stats", expanding by region or drilling down.
- **Composite key** fits when direct lookup by the pair (`region`, `category`), joining with other datasets, or mapping to table rows is needed.

Since Java 16 (and stabilized in Java 17+), `record` provides a concise way to create value keys with consistent `equals`/`hashCode`. Java 17+ example, save as `GroupCompositeKey.java`:

```java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class GroupCompositeKey {
    record Order(String region, String category) {}
    record Segment(String region, String category) {}

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("North", "Books"),
                new Order("North", "Office"),
                new Order("South", "Books"),
                new Order("North", "Books")
        );

        Map<Segment, Long> grouped = orders.stream().collect(
                Collectors.groupingBy(
                        order -> new Segment(order.region(), order.category()),
                        LinkedHashMap::new,
                        Collectors.counting()
                ));

        grouped.forEach((key, count) ->
                System.out.println(key + " -> " + count));
    }
}
```

```bash
javac GroupCompositeKey.java
java GroupCompositeKey
```

```text
Segment[region=North, category=Books] -> 2
Segment[region=North, category=Office] -> 1
Segment[region=South, category=Books] -> 1
```

This problem uses only one level of `groupingBy`, with the key being a **combination of two criteria**. `LinkedHashMap::new` ensures sequential Stream execution reflects the order in which keys were first added. In a Java 8–only environment, write an immutable key class with complete `equals` and `hashCode`, or use an existing key type with clear semantics. Do not arbitrarily concatenate strings as `region + "|" + category`, because the separator may appear in the data itself, causing collisions or parsing bugs.

If there are more than two or three levels and the levels frequently change per user request, consider a normalized data model or multi-field key representation; an overly deep chain of nested collectors can be hard to maintain.

## 11. Parallelism: `groupingBy` and `groupingByConcurrent`

Both collectors are still supported, with different contracts:

- `groupingBy(...)` **is not a concurrent collector**. On a parallel Stream, Java may split the source into temporary group results and then **merge** the maps; merging many large maps can be expensive.
- `groupingByConcurrent(...)` produces a `ConcurrentMap` and has `CONCURRENT`/`UNORDERED` characteristics. It fits when groups do not need element encounter order and parallel efficiency matters. Do not switch to it automatically just because `parallel()` is present.

You can nest two concurrent collectors when two-level counting is needed and ordering does not matter. Save as `GroupConcurrentDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class GroupConcurrentDemo {
    static final class Event {
        final String region;
        final String type;

        Event(String region, String type) {
            this.region = region;
            this.type = type;
        }
    }

    public static void main(String[] args) {
        List<Event> events = Arrays.asList(
                new Event("North", "ERROR"),
                new Event("North", "OK"),
                new Event("South", "ERROR"),
                new Event("North", "ERROR")
        );

        ConcurrentMap<String, ConcurrentMap<String, Long>> counts =
                events.parallelStream().collect(
                        Collectors.groupingByConcurrent(
                                e -> e.region,
                                Collectors.groupingByConcurrent(
                                        e -> e.type,
                                        Collectors.counting()
                                )
                        )
                );

        Map<String, Map<String, Long>> display = new TreeMap<>();
        counts.forEach((region, byType) ->
                display.put(region, new TreeMap<>(byType)));

        System.out.println(display);
    }
}
```

```bash
javac GroupConcurrentDemo.java
java GroupConcurrentDemo
```

```text
{North={ERROR=2, OK=1}, South={ERROR=1}}
```

`ConcurrentMap` itself has no guaranteed iteration order, so the example copies data **after collection finishes** into `TreeMap`s solely for deterministic display. Counting is an order-independent aggregation; therefore two concurrent levels are a reasonable choice for this data.

**Do not misunderstand:** the result of `groupingByConcurrent(key)` may contain `List<T>`, yet the API does not guarantee those sublists are thread-safe for user modifications performed after `collect`, nor does it preserve encounter order. If transaction lists must match occurrence order, prefer `groupingBy` with an ordered source or add an explicit sort step.

Using concurrent reduction depends on having a parallel stream, the `CONCURRENT` characteristic of the collector, and the ordering constraints of the Stream/collector. Parallel is not inherently faster; splitting work, synchronization, allocation, and lock contention also have costs. Measure on real data rather than guessing.

## 12. Common mistakes in multi-level grouping

### 12.1. Manually adding into a shared `Map` inside `forEach`

Incorrect pattern when running in parallel:

```java
// Flawed design: shared mutable Map/List written concurrently by multiple threads.
Map<String, List<Order>> shared = new HashMap<>();
orders.parallelStream().forEach(order ->
        shared.computeIfAbsent(order.region, key -> new ArrayList<>()).add(order));
```

*This snippet illustrates a bug; `Order`, `orders`, and imports would be required if attempting to compile.* `HashMap`/`ArrayList` are not safe for concurrent modification by multiple threads. Use `collect(groupingBy(...))` so the library manages intermediate containers; use `groupingByConcurrent` when unordered semantics are acceptable and requirements are confirmed.

### 12.2. Null keys or unexpectedly mutating keys

Classifiers should return valid and **stable** keys. In JDK implementations, `groupingBy` requires non-null classifier results even though some map implementations allow null keys; therefore missing keys must be handled beforehand:

```java
order -> order.region == null ? "UNKNOWN" : order.region
```

This snippet applies only to an `Order` type having a `region` field. Normalization must make business sense: should `"north"`, `"North"`, and `" NORTH "` be treated as the same region? Define rules before grouping.

Avoid using mutable objects as `HashMap` keys and then changing fields participating in `equals`/`hashCode` after insertion into the map; group lookup can break.

### 12.3. Depending on `HashMap` order or `toSet()` output

Do not write tests like "`grouped.toString()` must match order X" without specifying a `mapFactory`/`comparator`. `groupingBy(classifier)` promises no specific map type; `toSet()` promises no element order. For deterministic tests, use `TreeMap` for keys and sort any data being compared.

### 12.4. Choosing the wrong leaf collector

- `groupingBy(..., toMap(...))` can throw `IllegalStateException` if elements within the **same group** produce duplicate keys without specifying a merge function for `toMap`.
- `toSet()` removes "duplicate" elements according to `equals`/`hashCode`; if two identical transactions must both be kept, use `toList()`.
- `Collectors.toList()` makes no guarantees about list type, mutability, serializability, or thread safety. When you need those, choose an API with an explicit contract such as `toCollection(ArrayList::new)`.
- `maxBy`/`minBy` yield `Optional<T>` at the leaves; handle `Optional` explicitly before displaying or returning from an API.

### 12.5. Modifying source data while the Stream is running

Classifiers, mappers, and downstream collectors should be **non-interfering**, never modifying the source collection being traversed and never writing external mutable state. If you want to adjust output objects, add an appropriate `map` step or collect the result and transform it after the pipeline finishes.

### 12.6. Confusing absent groups with empty groups

`groupingBy` creates a group when it encounters an element with that key. You cannot infer that "not finding `North/Books` in the map" equals an explicitly computed group with `count=0`. Reports must agree on how unseen combinations are represented: omitted, padded with `0`, or derived from a fixed catalog.

### 12.7. Using Streams for data that should not all live in RAM

Nested maps and leaf containers have memory overhead scaling with element count and group count. For database tables with millions of rows, consider performing multi-column `GROUP BY` in SQL and loading only aggregated results into Java. Streams fit data already in the application tier or appropriately sized datasets; they do not automatically replace database aggregation.

## 13. Practice: check your understanding

**Exercise 1.** Given a list of `Employee`s with `department`, `level`, and `salary`, write a grouping into `Map<String, Map<String, Long>>` for **total salary** by department → level. To test stdout deterministically, use `TreeMap::new` at both levels.

**Exercise 2.** Modify Exercise 1 to count employees per department/level pair. Which single leaf downstream needs to change?

**Exercise 3.** For (department, level) pairs with no employees yet, does `groupingBy` automatically create a group containing `0`? Explain.

**Exercise 4.** A group needs both employee count and highest salary. Should you retain every employee in a `List` and post-process, or build a purpose-built aggregating downstream collector? Which is easier to implement first, and when is optimization needed?

Standalone sample solution for Exercises 1–2. Save as `GroupExercise.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupExercise {
    static final class Employee {
        final String department;
        final String level;
        final long salary;

        Employee(String department, String level, long salary) {
            this.department = department;
            this.level = level;
            this.salary = salary;
        }
    }

    public static void main(String[] args) {
        List<Employee> employees = Arrays.asList(
                new Employee("IT", "Junior", 100),
                new Employee("IT", "Senior", 200),
                new Employee("Ops", "Junior", 90),
                new Employee("IT", "Junior", 120)
        );

        Map<String, Map<String, Long>> salaryByGroup =
                employees.stream().collect(
                        Collectors.groupingBy(
                                e -> e.department,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        e -> e.level,
                                        TreeMap::new,
                                        Collectors.summingLong(e -> e.salary)
                                )
                        )
                );

        Map<String, Map<String, Long>> countByGroup =
                employees.stream().collect(
                        Collectors.groupingBy(
                                e -> e.department,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        e -> e.level,
                                        TreeMap::new,
                                        Collectors.counting()
                                )
                        )
                );

        System.out.println("salary = " + salaryByGroup);
        System.out.println("count = " + countByGroup);
    }
}
```

```bash
javac GroupExercise.java
java GroupExercise
```

```text
salary = {IT={Junior=220, Senior=200}, Ops={Junior=90}}
count = {IT={Junior=2, Senior=1}, Ops={Junior=1}}
```

Answer to Exercise 3: **no**; only groups observed in the source data exist. Answer to Exercise 4: for simple requirements and small datasets, grouping into a list can be readable and fast enough. For large datasets or when only summary metrics are needed, use specialized collectors (e.g., `summarizingLong`, a custom collector, or an appropriate statistical reduction) to avoid retaining all objects at the leaves. When writing a custom collector, ensure `supplier`/`accumulator`/`combiner`/`finisher` are valid for parallel execution.

## 14. Project adoption checklist

- How many **key levels** do I need, and what value type is needed **at the leaves**?
- Does each classifier return a stable, non-`null` key normalized according to business rules?
- Must an absent group key be filled in with `0` for reporting?
- Have I chosen `toList`, `counting`, `summingLong`, or another appropriate collector instead of storing excess data?
- Does key ordering matter at **every level**? Do I need `TreeMap`, `LinkedHashMap`, or leaf sorting?
- Do I need to preserve element encounter order within groups, especially when considering `groupingByConcurrent`?
- Are duplicate keys, nulls, malformed values, and post-grouping mutations explicitly handled?
- Have I checked memory usage, dataset size, and whether aggregation belongs in the database?
- Must the code run on Java 8 or JDK 17+? Am I using APIs like `filtering` or `record` that require a newer version?

## 15. Current official API references

- Oracle Java SE 26 — `Collectors`, `groupingBy`/`groupingByConcurrent` overloads and downstream collectors: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html
- Oracle Java SE 26 — `java.util.stream`, Reduction/Mutable reduction/Ordering/Parallelism: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- Oracle Java SE 26 — `Collector` (supplier, accumulator, combiner, finisher, characteristics): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html
- Oracle Java SE 26 — `TreeMap` and sorted keys: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeMap.html

**Takeaway:** `groupingBy` can accept another `groupingBy` as its downstream to build multi-level nested maps. Order classifiers from outside in; put the needed aggregation at the leaves; choose `mapFactory`/ordering explicitly when results must be deterministic; consider `groupingByConcurrent` only when ordering is unneeded and practical benefits exist.
