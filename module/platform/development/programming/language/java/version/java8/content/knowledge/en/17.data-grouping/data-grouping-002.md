# Downstream collectors and per-group aggregation (Java 8)

In **Data Grouping**, `Collectors.groupingBy(...)` does more than collect elements into `Map<K, List<T>>`. By passing a **downstream collector**, you also specify **what result each group accumulates into**: a count, sum, average, set of unique values, joined string of names, multi-metric statistics, or a second-level grouping map. This performs aggregation in a single pipeline pass, avoiding collecting full lists per group only to loop over them afterward.

The APIs in this lesson belong to `java.util.stream.Collectors` in **Java 8** and still apply in modern Java. Examples compile at the Java 8 level; on newer JDKs, they run normally as well.

## 1. What is a downstream collector?

Simple pattern:

```java
// Syntax illustration; variables and functions are provided by the application.
Map<K, List<T>> groups =
    stream.collect(Collectors.groupingBy(classifier));
```

By default, each element `T` is placed into the group with key `K` produced by `classifier`; the result for each key is a `List<T>`.

Pattern with a downstream:

```java
// Conceptual signature illustration, not a standalone program.
Map<K, D> result =
    stream.collect(Collectors.groupingBy(classifier, downstream));
```

Here, elements are still grouped by `classifier`, but **the value for each key** becomes the result `D` produced by `downstream`. Examples:

- `counting()`: `Map<K, Long>`, each key holds the element count.
- `summingInt(mapper)`: `Map<K, Integer>`, each key holds the sum of numeric values extracted by `mapper`.
- `mapping(mapper, toSet())`: `Map<K, Set<U>>`, each key holds distinct `U` values.
- `joining(", ")` or `mapping(..., joining(", "))`: `Map<K, String>`, each key holds the joined string.
- `summarizingInt(mapper)`: `Map<K, IntSummaryStatistics>`, each key has count, sum, min, max, and average.
- `groupingBy(secondClassifier, counting())`: `Map<K, Map<K2, Long>>`, two-level grouping followed by counting.

Processing diagram:

```text
Stream<T>
    │
    ├─ classifier(element) ──> key K
    │
    └─ groupingBy
         ├─ group A → downstream receives elements of A → D_A
         ├─ group B → downstream receives elements of B → D_B
         └─ group C → downstream receives elements of C → D_C

Result: Map<K, D>
```

**Core point:** a downstream does not run as an independent terminal operation on a new `Stream` per group. It is part of the **overall collector** executed by `collect(...)`. The framework coordinates creating, updating, and combining the accumulation state for each group.

## 2. Three groupingBy overloads to distinguish

| Syntax | Value per key | When to use |
| --- | --- | --- |
| `groupingBy(classifier)` | `List<T>` | Want to keep all elements in each group |
| `groupingBy(classifier, downstream)` | Result `D` of the downstream | Want to count/sum/map/aggregate per group |
| `groupingBy(classifier, mapFactory, downstream)` | Still `D`, but chooses the outer `Map` type | Need `TreeMap` by key, `LinkedHashMap` by insertion order, or a specific `Map` type |

`classifier` produces the group key. A `mapFactory` such as `TreeMap::new` only determines the structure of the **outer Map**, without changing the downstream's computation algorithm.

In Java 8, these methods have the generic signatures:

```java
// Simplified signatures for reading the API, not code to put inside main:
<T, K> Collector<T, ?, Map<K, List<T>>>
    groupingBy(Function<? super T, ? extends K> classifier)

<T, K, A, D> Collector<T, ?, Map<K, D>>
    groupingBy(Function<? super T, ? extends K> classifier,
               Collector<? super T, A, D> downstream)

<T, K, D, A, M extends Map<K, D>> Collector<T, ?, M>
    groupingBy(Function<? super T, ? extends K> classifier,
               Supplier<M> mapFactory,
               Collector<? super T, A, D> downstream)
```

With a downstream, type **`D` differs from the input element type `T`**. For instance, when counting orders, `T` is `Sale` while `D` is `Long`. This is a major advantage: no need to create `List<Sale>` just to call `size()` afterward.

## 3. Complete example: counting, summing, and statistics per region

We have sales transactions containing region, item name, and units. Requirements:

1. Count transactions by region.
2. Compute total units by region.
3. Get the list of **distinct items** in each region.
4. Get count, sum, min, max, and average statistics on transaction units.

File **`GroupSummaryDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class GroupSummaryDemo {
    static final class Sale {
        private final String region;
        private final String item;
        private final int units;

        Sale(String region, String item, int units) {
            this.region = region;
            this.item = item;
            this.units = units;
        }

        String getRegion() { return region; }
        String getItem() { return item; }
        int getUnits() { return units; }
    }

    public static void main(String[] args) {
        List<Sale> sales = Arrays.asList(
            new Sale("North", "Book", 2),
            new Sale("South", "Pen", 5),
            new Sale("North", "Pen", 3),
            new Sale("North", "Book", 4),
            new Sale("South", "Book", 1)
        );

        Map<String, Long> counts = sales.stream().collect(
            Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.counting()));

        Map<String, Integer> unitsByRegion = sales.stream().collect(
            Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.summingInt(Sale::getUnits)));

        Map<String, Set<String>> items = sales.stream().collect(
            Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.mapping(
                    Sale::getItem,
                    Collectors.toCollection(LinkedHashSet::new))));

        Map<String, IntSummaryStatistics> stats = sales.stream().collect(
            Collectors.groupingBy(
                Sale::getRegion,
                TreeMap::new,
                Collectors.summarizingInt(Sale::getUnits)));

        System.out.println("counts=" + counts);
        System.out.println("units=" + unitsByRegion);
        System.out.println("items=" + items);

        stats.forEach((region, s) -> System.out.printf(Locale.ROOT,
            "%s count=%d sum=%d min=%d max=%d avg=%.2f%n",
            region, s.getCount(), s.getSum(),
            s.getMin(), s.getMax(), s.getAverage()));
    }
}
```

Compile and run with an installed JDK:

```bash
javac -encoding UTF-8 GroupSummaryDemo.java
java GroupSummaryDemo
```

Exact output:

```text
counts={North=3, South=2}
units={North=9, South=6}
items={North=[Book, Pen], South=[Pen, Book]}
North count=3 sum=9 min=2 max=4 avg=3.00
South count=2 sum=6 min=1 max=5 avg=3.00
```

**Explanation of each downstream:**

- `counting()` counts each element in the group once; the value type is `Long`. `North` has three rows, `South` has two rows.
- `summingInt(Sale::getUnits)` extracts `units` from each `Sale` and sums them, so `North = 2 + 3 + 4 = 9`, `South = 5 + 1 = 6`. This is the **total units**, not the number of transactions.
- `mapping(Sale::getItem, toCollection(LinkedHashSet::new))` converts each `Sale` to its item name **only during per-group collection**, then collects names into a `LinkedHashSet` to deduplicate while preserving insertion order.
- `summarizingInt(Sale::getUnits)` packs multiple related statistics into **one object**, `IntSummaryStatistics`, per region. `getCount()` and `getSum()` return `long`; `getAverage()` returns `double`. In this example, the average `3.00` is the average units **per transaction**, not the regional total.
- Using `TreeMap::new` ensures region keys print in deterministic order; if `mapFactory` is omitted, you must not rely on any specific key order or map type.

Each `sales.stream()` call above creates **a new Stream**. You cannot call `collect` a second time on the same already-consumed `Stream` object. If multiple aggregations are needed, consider `summarizingInt` to avoid multiple passes when the metrics serve a single purpose.

### Reading the result table accurately

| Region | Transactions | Total units | Min | Max | Average units/transaction |
| --- | ---: | ---: | ---: | ---: | ---: |
| North | 3 | 9 | 2 | 4 | 3.00 |
| South | 2 | 6 | 1 | 5 | 3.00 |

Do not confuse `counting()` with `summingInt(s -> s.getUnits())`: one counts **records**, the other sums **a numeric field**. When applying this to revenue, choose an appropriate numeric type and rounding policy (e.g., `BigDecimal` for currency); do not default to floating-point numbers for financial settlement.

## 4. mapping: transforming values inside a group

A very common case: the source data is `Employee`, but the desired value in the map is only **employee names**. Pattern:

```java
// Assuming List<Employee> employees,
// Employee::getTeam, and Employee::getName already exist.
Map<String, List<String>> namesByTeam = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::getTeam,
        Collectors.mapping(Employee::getName,
                           Collectors.toList())));
```

This is an **illustrative snippet dependent on the `Employee` class and `employees` variable**, not a standalone file. The pipeline groups by `getTeam` and then downstream `mapping` converts each `Employee` in the group into a `String` and collects it into a `List`.

Semantic differences:

```text
groupingBy(Employee::getTeam)
    → Map<String, List<Employee>>

groupingBy(Employee::getTeam,
           mapping(Employee::getName, toList()))
    → Map<String, List<String>>

groupingBy(Employee::getTeam,
           mapping(Employee::getName, joining(" | ")))
    → Map<String, String>
```

You do not have to build `Map<String, List<Employee>>` and then loop over each list to extract `name`. Downstream `mapping` clearly expresses that **the accumulated element of a group is projected data**. If the goal is to transform every element uniformly before grouping, `stream.map(...)` can also work, provided the elements after `map` still retain enough information to compute the group key. Use downstream `mapping` when you want to compute the key from the original object while collecting transformed values.

## 5. Complete example: joining names, nested groups, and finalizing each group

We have employees belonging to teams and roles. Goals:

- Join names by team.
- Count employees by **team → role**.
- Collect a list of names that is **unmodifiable through the List API** for each team.

File **`GroupProjectionDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class GroupProjectionDemo {
    static final class Employee {
        final String team;
        final String role;
        final String name;

        Employee(String team, String role, String name) {
            this.team = team;
            this.role = role;
            this.name = name;
        }

        String getTeam() { return team; }
        String getRole() { return role; }
        String getName() { return name; }
    }

    public static void main(String[] args) {
        List<Employee> people = Arrays.asList(
            new Employee("Backend", "Developer", "An"),
            new Employee("Backend", "Developer", "Binh"),
            new Employee("Backend", "QA", "Chi"),
            new Employee("Platform", "SRE", "Dung"),
            new Employee("Platform", "SRE", "Em"),
            new Employee("Platform", "Developer", "Giang")
        );

        Map<String, String> names = people.stream().collect(
            Collectors.groupingBy(
                Employee::getTeam,
                TreeMap::new,
                Collectors.mapping(
                    Employee::getName, Collectors.joining(" | "))));

        Map<String, Map<String, Long>> roleCounts =
            people.stream().collect(
                Collectors.groupingBy(
                    Employee::getTeam,
                    TreeMap::new,
                    Collectors.groupingBy(
                        Employee::getRole,
                        TreeMap::new,
                        Collectors.counting())));

        Map<String, List<String>> readOnlyNames =
            people.stream().collect(
                Collectors.groupingBy(
                    Employee::getTeam,
                    TreeMap::new,
                    Collectors.collectingAndThen(
                        Collectors.mapping(
                            Employee::getName, Collectors.toList()),
                        Collections::unmodifiableList)));

        System.out.println("names=" + names);
        System.out.println("roleCounts=" + roleCounts);
        System.out.println("readOnlyNames=" + readOnlyNames);
    }
}
```

```bash
javac -encoding UTF-8 GroupProjectionDemo.java
java GroupProjectionDemo
```

```text
names={Backend=An | Binh | Chi, Platform=Dung | Em | Giang}
roleCounts={Backend={Developer=2, QA=1}, Platform={Developer=1, SRE=2}}
readOnlyNames={Backend=[An, Binh, Chi], Platform=[Dung, Em, Giang]}
```

Notable points:

1. `mapping(Employee::getName, joining(" | "))` converts objects to names and joins them with a delimiter. Each team receives one `String`.
2. `groupingBy(Employee::getRole, TreeMap::new, counting())` is the **downstream of the team-level groupingBy**. Thus each team gets a role map; each role gets a count.
3. `collectingAndThen(downstream, finisher)` performs a finishing step on **each downstream result**. Here, the downstream produces a list of names, and the finisher wraps it with `Collections.unmodifiableList`.
4. `Collections.unmodifiableList` prevents modification through the returned list. It is a **read-only view**, not automatically a deep copy and does not make inner objects immutable. Creating an independent snapshot requires stating copy requirements and designing accordingly.
5. `TreeMap` at both grouping levels makes key order deterministic. An outer `TreeMap` alone does not control the ordering of inner maps, so the example specifies the factory at both levels.

Here **nested grouping** fits because the problem genuinely has two grouping axes. Do not nest many levels just to write "clever" code: if the result becomes hard to read, name types explicitly, split into small methods, or create meaningful report objects.

## 6. Common downstreams and how to choose

| Java 8 Downstream | Result type **per group** | Question answered |
| --- | --- | --- |
| `counting()` | `Long` | How many records are there? |
| `summingInt(ToIntFunction<T>)` | `Integer` | What is the sum of an `int` field? |
| `summingLong(ToLongFunction<T>)` | `Long` | What is the sum of a `long` field or values mapped to `long`? |
| `averagingInt(ToIntFunction<T>)` | `Double` | What is the average of an `int` field? |
| `summarizingInt(ToIntFunction<T>)` | `IntSummaryStatistics` | Count, sum, min, max, and average in one result? |
| `minBy(comparator)` / `maxBy(comparator)` | `Optional<T>` | Minimum/maximum element by a criterion? |
| `mapping(fn, toList())` | `List<U>` | Which information to extract from each object? |
| `mapping(fn, toSet())` | `Set<U>` | Want a collection of distinct values? |
| `mapping(fn, joining(", "))` | `String` | Want to join information into a string? |
| `groupingBy(secondFn, counting())` | `Map<K2, Long>` | Want second-level grouping and counting? |
| `collectingAndThen(downstream, finisher)` | Return type of `finisher` | Want to post-process each group's final result? |
| `reducing(...)` | Depends on overload | Want a custom reduction per group? |

**Numeric statistics:** alongside `summarizingInt`, Java 8 also provides `summarizingLong` and `summarizingDouble`. `averagingDouble` has the same floating-point precision issues as ordinary `double` arithmetic. For monetary values, financial results need decimal accuracy, so choose an exact numeric representation and rounding rules (typically `BigDecimal`) instead of implicitly using `double`.

**Choosing min/max:** `Collectors.maxBy(Comparator.comparingInt(Employee::getAge))` returns `Optional<Employee>` for each group; handle `Optional` according to contract when mapping to a DTO or report. Even though `groupingBy` normally creates groups only when elements exist, still design explicit absence handling instead of calling `get()` unconditionally in general-purpose APIs.

**Choosing reducing:** `reducing` is useful when you have a combining operation that obeys *associativity* and a correct identity value. For standard counts, sums, mins, maxes, and statistics, specialized collectors are usually easier to read and reduce the risk of violating associativity rules.

## 7. Filtering before grouping vs. conditional computation inside groups

This is an area that easily leads to **missing groups in reports**.

Suppose there are three categories: A, B, and C. **B has records, but none of them are accepted**. There are two distinct requirements:

- Only care about groups that **have accepted records** → filter before `groupingBy`.
- Need to report **every group appearing in the source**, including groups with 0 accepted records → still group everything, and have the downstream sum how many times the condition is true.

File **`GroupFilteringScopeDemo.java`** (Java 8):

```java
import java.util.*;
import java.util.stream.*;

public class GroupFilteringScopeDemo {
    static final class Entry {
        final String category;
        final boolean accepted;

        Entry(String category, boolean accepted) {
            this.category = category;
            this.accepted = accepted;
        }
    }

    public static void main(String[] args) {
        List<Entry> entries = Arrays.asList(
            new Entry("A", true),
            new Entry("A", false),
            new Entry("B", false),
            new Entry("C", true)
        );

        // Only group elements that satisfy the condition.
        Map<String, Long> afterFilter = entries.stream()
            .filter(e -> e.accepted)
            .collect(Collectors.groupingBy(
                e -> e.category,
                TreeMap::new,
                Collectors.counting()));

        // Still create a group for every category present in the source.
        Map<String, Long> perGroup = entries.stream()
            .collect(Collectors.groupingBy(
                e -> e.category,
                TreeMap::new,
                Collectors.summingLong(
                    e -> e.accepted ? 1L : 0L)));

        // When only splitting into two true/false groups.
        Map<Boolean, Long> partition = entries.stream()
            .collect(Collectors.partitioningBy(
                e -> e.accepted,
                Collectors.counting()));

        System.out.println("afterFilter=" + afterFilter);
        System.out.println("perGroup=" + perGroup);
        System.out.println("accepted=" + partition.get(true)
            + ", rejected=" + partition.get(false));
    }
}
```

```bash
javac -encoding UTF-8 GroupFilteringScopeDemo.java
java GroupFilteringScopeDemo
```

```text
afterFilter={A=1, C=1}
perGroup={A=1, B=0, C=1}
accepted=2, rejected=2
```

**Why do they differ?**

- `filter(e -> e.accepted)` runs **before** the collector sees any elements. Group `B` has no elements left to initialize it, so **there is no key B** in `afterFilter`.
- `summingLong(e -> e.accepted ? 1L : 0L)` still sends **every record** into groups by `category`. Group B is created, but all additions equal 0.
- `partitioningBy(predicate, downstream)` is specifically for **the two sides of a Boolean condition**. With `counting()`, it returns counts for `true` and `false`, rather than creating a map by category.

If the requirement is "report all categories defined in the system, including categories **not appearing in the source**", even `perGroup` above is insufficient: `groupingBy` does not generate keys for completely absent categories. You must reconcile the result against a canonical category list and fill in default values **after aggregation**, or design another input meeting the contract.

**Version note:** this lesson uses only APIs available since Java 8. When reading examples on newer JDKs, do not assume a downstream method introduced after Java 8 will compile directly when `--release 8` is set.

## 8. How groupingBy with downstream differs from partitioningBy

`groupingBy(classifier, downstream)` fits when the classifier returns **multiple key values**: team, region, status, transaction type, etc. `partitioningBy(predicate, downstream)` fits when you only want **true/false** based on one condition.

| Property | `groupingBy` | `partitioningBy` |
| --- | --- | --- |
| Key | Type `K` produced by classifier | `Boolean` |
| Possible groups | One group per key encountered in source | Two partitions: `true` / `false` |
| When a group has no elements | Key does not appear in result `Map` | Both `Boolean` keys are provided; downstream receives an empty partition if needed |
| Downstream | Yes | Yes |
| Example | `groupingBy(Sale::getRegion, counting())` | `partitioningBy(x -> x.accepted, counting())` |

Do not use `partitioningBy` merely because there happen to be two groups during testing: two business keys like `"North"`/`"South"` are still grouping keys that may expand to more values. `partitioningBy` directly expresses the question "passes / does not pass the condition?".

## 9. Outer Map, ordering, empty groups, and null

### 9.1. Do not assume result ordering

`Collectors.groupingBy(classifier, downstream)` does not guarantee the implementation type or iteration order of the `Map`. If you need keys in lexicographical order, you can use:

```java
// In the context of Sale and sales from Example 3.
Map<String, Long> result = sales.stream().collect(
    Collectors.groupingBy(Sale::getRegion,
        TreeMap::new, Collectors.counting()));
```

If you want to preserve **first-appearance key order**, you can use `LinkedHashMap::new` with an ordered source (such as a `List`) when executing sequentially. Do not infer ordering from `HashMap.toString()`. If stable output is needed for reporting, specify ordering in the output contract rather than depending on implementation details.

### 9.2. Null keys are not an implicitly accepted group

Do not let a classifier return `null` without a policy. `groupingBy` collectors in Java can reject null keys and throw `NullPointerException`. With external data, **filter out records missing keys** or replace them with an explicit valid key such as `"UNKNOWN"` if business logic permits:

```java
// Illustration in the context of the sales source.
Map<String, Long> counts = sales.stream()
    .filter(s -> s.getRegion() != null)
    .collect(Collectors.groupingBy(
        Sale::getRegion, Collectors.counting()));
```

Filtering out data is a business decision: if errors need to be tracked or reported to users, retain that information rather than silently discarding it. Do not conflate an actual region named `"UNKNOWN"` with a missing-key region unless the contract allows it.

### 9.3. A group with no records differs from a group with result 0

With `Map<String, Long>`, `!map.containsKey("B")` and `map.get("B") == 0L` represent two different facts: either B never formed a group in the result, or B formed a group whose total is 0. If a downstream API needs to distinguish these two states, do not use `getOrDefault("B", 0L)` and lose the distinction of whether B existed in the source.

### 9.4. Each group has its own accumulation collector

A misconception is that the downstream "re-runs the entire Stream for each group." In reality, a single terminal `collect` coordinates feeding each element into the accumulator of **its corresponding key**; in parallel execution, the framework can also combine partial states. Thus a single `groupingBy(classifier, downstream)` can express reduction without creating intermediate `List<T>` instances.

Do not treat the `Map<K, D>` produced by `collect` as automatically immutable, synchronized, or thread-safe. Choose a factory or apply an appropriate publication policy after collection completes.

## 10. Statistical accuracy, distribution, and performance

- **Numeric types:** `counting()` produces `Long`; `summingInt()` produces `Integer` and can overflow if the sum exceeds `int` limits. If sums may be large, extract `long` and use `summingLong()`; for money, use exact decimal types and a defined rounding rule.
- **Averages:** `averagingInt()`/`summarizingInt()` return averages as `double`; verify whether the domain tolerates rounding error. Do not average group averages to compute an overall average when group sizes differ.
- **Min/max:** `minBy`/`maxBy` use a `Comparator` defining a clear order; when ties exist, do not expect a specific record to be chosen by an undefined secondary rule.
- **Result size:** `groupingBy(..., counting())` keeps only counts per key, generally using less memory than `groupingBy(...)` which keeps all elements per group. Still, if the number of distinct keys is huge, the `Map` itself can become large.
- **Parallel Stream:** standard `groupingBy` is not a concurrent collector. Merging per-thread maps during parallel execution can be expensive; `groupingByConcurrent` exists in Java 8 as a concurrent collector **without encounter-order guarantees**. Consider it only when ordering constraints allow and benchmarks demonstrate gains.
- **Side effects:** classifiers and mappers should be independent, avoid modifying external lists/maps, and not rely on invocation order. In particular, do not write into a shared `ArrayList` inside `parallelStream().forEach(...)` as a substitute for a collector.
- **Data source:** define handling for null, missing keys, duplicate records, malformed data, and valid key sets before computing statistics. A collector does not infer business rules.

If a real-time report needs continuous updates, `collect` typically returns a snapshot after a single pass over finite input. It does **not** turn itself into a stateful stream-processing engine for unbounded data; choose tools and state lifecycles appropriate to continuous, unbounded streams.

## 11. Common mistakes with downstream collectors

| Mistake | Why it produces wrong results | Resolution |
| --- | --- | --- |
| Using `groupingBy(key)` and calling `list.size()` just to count | Retains all elements in memory when only counts are needed | `groupingBy(key, counting())` |
| Using `counting()` to compute total quantity | Counts records rather than summing quantities | `summingInt/Long(quantityMapper)` |
| Using `mapping(..., toSet())` expecting duplicates to remain | `Set` deduplicates | Use `toList()` if duplicates must be kept |
| Using `toSet()` when display order matters | Returned `Set` has no guaranteed order | `toCollection(LinkedHashSet::new)` when insertion order matters |
| Filtering before grouping when groups with 0 matching records must remain | Groups with no remaining elements disappear | Group all records and conditionally sum, or add missing keys afterward |
| Expecting `groupingBy` to generate keys absent from source | Collector only sees keys emitted by classifier | Reconcile against a canonical key set |
| Specifying `TreeMap` externally and expecting inner maps to be sorted | Outer map factory does not control inner `Map`s | Specify `mapFactory` for inner `groupingBy` as well |
| Using `toMap(key, value)` with potentially duplicate keys | Can throw an exception on duplicate keys | Use `groupingBy` or `toMap` with an explicit merge function |
| Calling `Optional.get()` from `maxBy/minBy` unchecked | Can throw `NoSuchElementException` on empty `Optional` | Handle absence via `Optional` APIs or an explicit contract |
| Assuming group keys accept null | Can throw `NullPointerException` | Clean/define null policy before grouping |
| Summing revenue as `double` when exact precision to small units is needed | Floating-point precision errors | Use exact numeric types and explicit rounding |
| Putting side effects inside classifiers/downstream mappers | Can depend on execution order and threading | Use pure functions, collect results, then orchestrate side effects |

## 12. Applied exercises and self-check

**Exercise 1 — order status statistics.** Given `Order(status, amountInCents)`, produce a `Map<String, Long>` counting orders by status; then produce a `Map<String, Long>` of total amount (in cents) by status. **Hint:** use the same classifier `Order::getStatus`, changing the downstream from `counting()` to `summingLong(Order::getAmountInCents)`. Remember to check overflow against data bounds.

**Exercise 2 — email list per team.** From `Employee(team, email)`, collect `Map<String, Set<String>>` to avoid duplicate emails while preserving insertion order within each team. **Hint:** `groupingBy(Employee::getTeam, mapping(Employee::getEmail, toCollection(LinkedHashSet::new)))`. Define null-email handling and format normalization before collecting.

**Exercise 3 — keeping groups with 0 approved records.** Given `Entry(category, approved)`, output the count of approved records for every category present. **Hint:** `groupingBy(category, summingLong(e -> e.approved ? 1L : 0L))`; do not filter `approved` before grouping.

**Question 1.** In `groupingBy(Employee::getTeam, counting())`, what is the type of each group's value?  
**Answer:** `Long`, not `List<Employee>`.

**Question 2.** What is the difference between `mapping(fn, toList())` and `mapping(fn, joining(", "))`?  
**Answer:** Both transform elements using `fn`; the downstream then produces `List<U>` or `String`, respectively. `joining` requires data of an appropriate character sequence type.

**Question 3.** In the `afterFilter` and `perGroup` example, why does key `B` appear only in `perGroup`?  
**Answer:** Filtering before grouping removes all `B` records; conditional summing still groups `B` and yields a sum of `0`.

**Question 4.** Why does `groupingBy(team, TreeMap::new, groupingBy(role, counting()))` not guarantee sorted inner role keys?  
**Answer:** `TreeMap::new` is used only for the team-level `Map`; the downstream `groupingBy(role, counting())` uses the default map factory, which makes no ordering promise. Specify `TreeMap::new` for the downstream too if needed.

**Question 5.** Why is `summarizingInt` useful when a group needs count, sum, min, max, and average?  
**Answer:** A single downstream collector produces an `IntSummaryStatistics` per group, avoiding multiple separate pipelines just to compute related metrics.

## Official Java documentation

- [Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collectors.html): `groupingBy` with downstream/mapFactory; `mapping`, `counting`, `summingInt`, `summarizingInt`, `collectingAndThen`, `partitioningBy`.
- [Java SE 8 — Collector](https://docs.oracle.com/en/java/javase/8/docs/api/java/util/stream/Collector.html): supplier, accumulator, combiner, finisher, and collector characteristics.
- [Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html): terminal `collect` and intermediate operations.
- [Java SE 8 — IntSummaryStatistics](https://docs.oracle.com/javase/8/docs/api/java/util/IntSummaryStatistics.html): reading count, sum, min, max, and average.

**Takeaway:** `groupingBy` decides **which group an element belongs to**; the downstream collector decides **what result each group produces**. Replacing `toList()` with `counting()`, `summingLong()`, `mapping()`, `summarizingInt()`, or another `groupingBy` directly expresses the report to build, reduces intermediate boilerplate, and clarifies the data contract.
