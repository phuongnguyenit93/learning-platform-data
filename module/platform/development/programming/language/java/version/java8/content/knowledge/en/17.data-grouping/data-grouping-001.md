# groupingBy and classifier in Java Stream

## Lesson Objectives

After this lesson, you can:

1. Explain how `Collectors.groupingBy` groups Stream elements into a `Map` and the role of the classifier function.
2. Choose the right one among the three `groupingBy` overloads to collect groups, compute per-group results, or choose the `Map` type.
3. Use downstream collectors such as `counting`, `mapping`, `summingInt`, `averagingInt`, and nested `groupingBy`.
4. Design stable grouping keys, handle unnormalized data, null keys, `Map` ordering, and empty groups.
5. Distinguish `groupingBy` from `groupingByConcurrent`, `toMap`, and `partitioningBy`; avoid side effects and false assumptions about parallelism.
6. Write and verify Java 17+ programs that use these APIs according to their contracts.

**Scope:** This content focuses on `groupingBy` and `classifier` introduced in the Java 8 Stream API and still used in modern Java. Some additional utilities, such as `Collectors.filtering` (Java 9+) and `Stream.toList()` (Java 16+), have their versions explicitly noted so they can be used appropriately on current JDKs.

## 1. The grouping problem: from elements to groups

Suppose a system has orders, each containing a city and an amount. We want to group orders from the same city into a list:

~~~text
Order("O1", "Ha Noi", 120)
Order("O2", "Da Nang",  80)
Order("O3", "Ha Noi",  60)
Order("O4", "Hue",     50)
Order("O5", "Da Nang",  40)

                  classifier = Order::city
                              |
                              v
Map<String, List<Order>>
  "Da Nang" -> [O2, O5]
  "Ha Noi"  -> [O1, O3]
  "Hue"     -> [O4]
~~~

The input elements have type `T` (`Order` in this example). The classifier transforms each element into a **group key** `K` (here, a `String` containing the city name). Elements whose keys are considered to belong to the same group are placed into the same `Map` value.

Common pattern:

~~~java
Map<K, List<T>> result = source.stream()
        .collect(Collectors.groupingBy(classifier));
~~~

This is a **generic code snippet**, not a standalone compilable program: `T`, `K`, `source`, and `classifier` represent concrete types/variables. `collect` is a terminal operation that triggers the pipeline; `groupingBy` creates a `Collector` describing how to accumulate the data.

### What is a Classifier?

A classifier is a function that takes **one element `T`** and returns **one key `K`**:

~~~text
Function<? super T, ? extends K>

T -> K
Order("O1", "Ha Noi", 120) -> "Ha Noi"
Order("O3", "Ha Noi",  60) -> "Ha Noi"
~~~

Common ways to determine keys:

- Method reference: `Order::city`, `Employee::department`.
- Conditional lambda: `order -> order.amount() >= 100 ? "LARGE" : "SMALL"`.
- String normalization: `name -> name.strip().toLowerCase(Locale.ROOT)`.
- Composite key: `employee -> new DepartmentStatus(employee.department(), employee.active())`.

The classifier **only determines the key**, not the aggregated value of each group. The value part is handled by a downstream collector; if no downstream is provided, the default is a list of the input elements.

## 2. Three main overloads of Collectors.groupingBy

The letters `T`, `K`, `D`, `A`, `M` below are generic type parameters; `A` is the internal intermediate accumulation state of the downstream collector.

| Form | Purpose | Result type |
|---|---|---|
| `groupingBy(classifier)` | Collect elements for each key into a `List` | `Map<K, List<T>>` |
| `groupingBy(classifier, downstream)` | Aggregate each group using another `Collector` | `Map<K, D>` |
| `groupingBy(classifier, mapFactory, downstream)` | Aggregate each group and specify the `Map` created | `M extends Map<K, D>` |

### 2.1. groupingBy(classifier)

~~~java
Map<String, List<Order>> byCity = orders.stream()
        .collect(Collectors.groupingBy(Order::city));
~~~

Elements with the same `city` value are placed into the same list. The one-argument form is semantically equivalent to `groupingBy(classifier, Collectors.toList())`.

**Important:** The Java API makes no guarantees about the specific `Map`/`List` implementation type, mutability, serializability, or thread-safety of the result. Do not design business logic assuming that the default `groupingBy` necessarily returns a `HashMap` or an `ArrayList`.

### 2.2. groupingBy(classifier, downstream)

~~~java
Map<String, Long> countByCity = orders.stream()
        .collect(Collectors.groupingBy(
                Order::city,
                Collectors.counting()
        ));
~~~

Instead of keeping `Order` objects, each key holds only a `Long` representing the number of elements in the group. The downstream can also produce a sum, average, set of names, statistics, or a nested `Map`.

### 2.3. groupingBy(classifier, mapFactory, downstream)

~~~java
Map<String, List<String>> idsByCity = orders.stream()
        .collect(Collectors.groupingBy(
                Order::city,
                TreeMap::new,
                Collectors.mapping(Order::id, Collectors.toList())
        ));
~~~

This is an **illustrative snippet** using the `orders` variable and `Order` record from the program in Section 3. `TreeMap::new` is a `Supplier<Map>` creating a `Map` whose keys are sorted in natural order; `mapping` transforms each `Order` into an `id` before collecting into a `List`.

Choose a `mapFactory` when you have specific requirements: `TreeMap` for sorted keys, `LinkedHashMap` when you want to preserve key insertion order in a sequential pipeline with encounter order, `EnumMap` for enum keys with an appropriate factory. With `TreeMap`, keys must be comparable or a suitable `Comparator` must be provided. Pay attention to the `Comparator`'s comparison relation because `TreeMap` determines whether two keys are in the "same group" via comparison, rather than solely via `equals`/`hashCode` like hash-based `Map`s.

## 3. Complete example: grouping orders by city

Save the following content to **GroupingByBasics.java**, then run with JDK 17+.

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupingByBasics {
    record Order(String id, String city, int amount) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O1", "Ha Noi", 120),
                new Order("O2", "Da Nang", 80),
                new Order("O3", "Ha Noi", 60),
                new Order("O4", "Hue", 50),
                new Order("O5", "Da Nang", 40)
        );

        Map<String, List<Order>> byCity = orders.stream()
                .collect(Collectors.groupingBy(Order::city));

        byCity.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .forEach(entry -> System.out.println(
                        entry.getKey() + " -> " +
                        entry.getValue().stream().map(Order::id).toList()
                ));

        Map<String, Long> counts = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::city,
                        Collectors.counting()
                ));

        System.out.println("counts=" + new TreeMap<>(counts));
        System.out.println("missing=" +
                byCity.getOrDefault("Can Tho", List.of()).size());
    }
}
~~~

Run:

~~~text
javac --release 17 GroupingByBasics.java
java GroupingByBasics
~~~

Output:

~~~text
Da Nang -> [O2, O5]
Ha Noi -> [O1, O3]
Hue -> [O4]
counts={Da Nang=2, Ha Noi=2, Hue=1}
missing=0
~~~

**Why is the output printed in order?**

- `byCity` is a `Map` without key-order guarantees; the code explicitly sorts entries using `comparingByKey()` before printing.
- With a `List` source that has encounter order, the `toList()` downstream collects elements within each group in encounter order; `O1` appears before `O3`.
- `new TreeMap<>(counts)` creates a key-ordered view for printing; the `Map` created by `groupingBy` itself must not be assumed to be sorted.
- The "Can Tho" group does not exist: `groupingBy` does not create keys for groups with no elements, so `getOrDefault` is used to return an empty list.

If the input `Stream` is empty, the result of `groupingBy` is an empty `Map`, not a `Map` containing every "possible" key.

## 4. Downstream collector: the value of each group need not be a List

A downstream receives the elements within each group and transforms them into a result `D`. Important current options:

| Downstream | Result in each group | Use case |
|---|---|---|
| `Collectors.toList()` | `List<T>` | Keep original elements |
| `Collectors.counting()` | `Long` | Count per group |
| `Collectors.mapping(mapper, toList())` | `List<U>` | Extract only required fields |
| `Collectors.mapping(mapper, toSet())` | `Set<U>` | Collect distinct values |
| `Collectors.summingInt(mapper)` | `Integer` | Sum an `int` field |
| `Collectors.summingLong(mapper)` | `Long` | Sum a `long` field |
| `Collectors.averagingInt(mapper)` | `Double` | Average of a numeric field |
| `Collectors.summarizingInt(mapper)` | `IntSummaryStatistics` | Get count, sum, min, max, and average together |
| `Collectors.maxBy(comparator)` | `Optional<T>` | Pick the maximum element by a criterion |
| `Collectors.groupingBy(otherClassifier)` | `Map<K2, List<T>>` | Multi-level grouping |

Example of total amount by city:

~~~java
Map<String, Integer> totalAmountByCity = orders.stream()
        .collect(Collectors.groupingBy(
                Order::city,
                Collectors.summingInt(Order::amount)
        ));
~~~

This is a **code snippet** using `orders` and `Order` as in Section 3. When the sum might exceed `int`, choose an appropriate numeric range, such as `summingLong` with an appropriate conversion, or `BigInteger` for large exact integers. Do not choose a collector solely for syntactic brevity if the business logic requires overflow protection.

### Distinguishing map from downstream mapping

~~~java
// Case 1: replace input elements with names before grouping.
employees.stream()
        .map(Employee::name);
// If continuing from here, the Stream only has names and no longer has team to group by.

// Case 2: group Employee by team, then keep only names in each group.
employees.stream()
        .collect(Collectors.groupingBy(
                Employee::team,
                Collectors.mapping(Employee::name, Collectors.toList())
        ));
~~~

Both snippets above are **illustrative fragments** using the `Employee` record in Section 5. In Case 2, the classifier is still invoked on `Employee`, while `mapping` is only applied to elements that have already been placed into a group.

## 5. Multi-level grouping, composite keys, and filtering within groups

You can group employees by `team` and then by `active` status, or create a record key containing both attributes. Which approach fits better depends on how the application queries the result:

- `Map<String, Map<Boolean, Long>>` fits when you want to query level by level.
- `Map<DepartmentStatus, Long>` fits when using the combination of both attributes as a single key.

A `record` in modern Java automatically generates `equals`/`hashCode` based on its components, making it suitable as an immutable key. If using a custom class, you must implement consistent `equals`/`hashCode` and avoid mutating state participating in key identity after inserting into the `Map`.

### Practical example with downstream and mapFactory

The file **GroupingByAnalytics.java** runs on JDK 17+:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupingByAnalytics {
    record Employee(String name, String team, int salary, boolean active) {}
    record DepartmentStatus(String team, boolean active) {}

    public static void main(String[] args) {
        List<Employee> employees = List.of(
                new Employee("An", "Platform", 120, true),
                new Employee("Binh", "Platform", 150, false),
                new Employee("Chi", "Sales", 90, true),
                new Employee("Dung", "Sales", 110, true),
                new Employee("Ha", "HR", 100, false)
        );

        Map<String, List<String>> names = employees.stream()
                .collect(Collectors.groupingBy(
                        Employee::team,
                        TreeMap::new,
                        Collectors.mapping(
                                Employee::name, Collectors.toList()
                        )
                ));

        Map<String, Integer> salaries = employees.stream()
                .collect(Collectors.groupingBy(
                        Employee::team,
                        Collectors.summingInt(Employee::salary)
                ));

        Map<String, Long> counts = employees.stream()
                .collect(Collectors.groupingBy(
                        Employee::team, Collectors.counting()
                ));

        Map<String, Map<Boolean, Long>> statusCounts = employees.stream()
                .collect(Collectors.groupingBy(
                        Employee::team,
                        Collectors.groupingBy(
                                Employee::active, Collectors.counting()
                        )
                ));

        Map<DepartmentStatus, Long> compositeKeyCounts = employees.stream()
                .collect(Collectors.groupingBy(
                        e -> new DepartmentStatus(e.team(), e.active()),
                        Collectors.counting()
                ));

        Map<String, List<String>> activeNames = employees.stream()
                .collect(Collectors.groupingBy(
                        Employee::team,
                        TreeMap::new,
                        Collectors.filtering(
                                Employee::active,
                                Collectors.mapping(
                                        Employee::name, Collectors.toList()
                                )
                        )
                ));

        Map<String, List<String>> filteredFirst = employees.stream()
                .filter(Employee::active)
                .collect(Collectors.groupingBy(
                        Employee::team,
                        TreeMap::new,
                        Collectors.mapping(
                                Employee::name, Collectors.toList()
                        )
                ));

        System.out.println("names=" + names);
        System.out.println("salaries=" + new TreeMap<>(salaries));
        System.out.println("counts=" + new TreeMap<>(counts));
        System.out.println("Platform.inactive=" +
                statusCounts.get("Platform").get(false));
        System.out.println("composite.Platform.inactive=" +
                compositeKeyCounts.get(
                        new DepartmentStatus("Platform", false)));
        System.out.println("activeNames=" + activeNames);
        System.out.println("filteredFirst=" + filteredFirst);
    }
}
~~~

Run:

~~~text
javac --release 17 GroupingByAnalytics.java
java GroupingByAnalytics
~~~

Output:

~~~text
names={HR=[Ha], Platform=[An, Binh], Sales=[Chi, Dung]}
salaries={HR=100, Platform=270, Sales=200}
counts={HR=1, Platform=2, Sales=2}
Platform.inactive=1
composite.Platform.inactive=1
activeNames={HR=[], Platform=[An], Sales=[Chi, Dung]}
filteredFirst={Platform=[An], Sales=[Chi, Dung]}
~~~

**Key takeaways:**

1. `names` uses the three-argument overload: classifier `Employee::team`, mapFactory `TreeMap::new`, and a `mapping` downstream to keep only names.
2. `salaries` uses `summingInt`; `counts` uses `counting`. Each group produces a number, not a list of employees.
3. `statusCounts` has two levels of grouping; each team has a `Map<Boolean, Long>` with only the statuses that occurred.
4. `compositeKeyCounts` uses the `DepartmentStatus` record as a composite key; querying with a new record having the same components still finds the right group thanks to `equals`/`hashCode`.
5. `activeNames` uses `Collectors.filtering` (available since Java 9): it creates keys for **every appearing team** and then keeps only active employees within each group. Because `HR` has an employee but none active, the `HR` key still exists with an empty list.
6. `filteredFirst` filters elements before grouping. The `HR` team is completely excluded, so the result does not contain the `HR` key.

**Do not confuse the two filtering operations:** `filter` before `groupingBy` changes the set of elements seen by the classifier, whereas downstream `filtering` only changes the contents of groups that have already been created. This is an important distinction when a report must display groups with zero values as well.

## 6. Designing correct and safe classifiers

### 6.1. Keys must accurately represent the "same group" relation

With hash-based `Map`s, keys that are equal according to `equals` and `hashCode` are grouped together. `String` is case-sensitive: `"Java"` and `"JAVA"` are two distinct keys. If you want to combine them:

~~~java
List<String> languages = List.of("JAVA", "java", "Go", "go", "Rust");

Map<String, Long> byCanonicalName = languages.stream()
        .collect(Collectors.groupingBy(
                name -> name.strip().toLowerCase(java.util.Locale.ROOT),
                Collectors.counting()
        ));
~~~

This is a **code snippet**; the result key/value pairs are `go` -> `2`, `java` -> `2`, `rust` -> `1`. `Locale.ROOT` helps perform technical normalization with minimal dependence on the machine's default locale; for proper names and language-specific rules, an appropriate business normalization policy is required. If Unicode characters have multiple equivalent representations, consider Unicode normalization according to your application's data rules.

A classifier should be **pure and deterministic**: the same element in the same logical state must produce the same key. Do not use current time, invocation counts, global counters, mutable shared data, or randomness as keys if reproducible grouping is the goal.

### 6.2. Do not arbitrarily return null keys

In common JDK implementations, `Collectors.groupingBy` throws a `NullPointerException` if the classifier returns `null`. The API contract makes no promise to support null keys; represent missing data with a **non-null** key by convention:

~~~java
Map<String, List<Employee>> byTeam = employees.stream()
        .collect(Collectors.groupingBy(
                e -> e.team() == null ? "UNKNOWN" : e.team()
        ));
~~~

This is a **code snippet** using `Employee` from Section 5; the sample records there all have non-null teams. In business domains where the value `"UNKNOWN"` could collide with real data, use an enum key or a dedicated type distinguishing "unknown"; do not accidentally merge two different states into one group.

### 6.3. Object keys must remain stable after collection

If you use a mutable object as a `HashMap` key and then mutate fields participating in `equals`/`hashCode`, group lookup with `get` can fail or the `Map` can become inconsistent. Use `String`, `enum`, a `record` containing immutable components, or an immutable value object. For custom keys, thoroughly check `equals`/`hashCode` and `Comparator` rules if using `TreeMap`.

### 6.4. Avoid stateful classifiers and side effects

A cautionary anti-pattern, **do not use in production code**:

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

Map<Integer, List<Order>> unstable = orders.parallelStream()
        .collect(Collectors.groupingBy(
                order -> counter.getAndIncrement() % 2
        ));
~~~

This is a **code snippet** using `orders` and `Order` from Section 3. The classifier depends on execution order and invocation count rather than properties of `Order`. In a parallel pipeline, execution scheduling can vary, so an `Order` has no fixed group. `AtomicInteger` only avoids certain race conditions on the counter; it does not turn this grouping rule into meaningful, deterministic business logic.

Additionally, do not modify the source `List` inside the classifier, do not use `forEach` to add elements into a shared `HashMap` as a replacement for `groupingBy`, and do not assume the classifier is called sequentially in exact encounter order.

## 7. Ordering and mutability of results

There are three kinds of order that are easy to confuse:

1. **Input element order (encounter order):** A `List` has a deterministic order; some other sources such as `HashSet` have no guaranteed iteration order.
2. **Element order in each group's `List`:** The `Collectors.toList()` downstream collects in encounter order when the `Stream` is ordered. If the `Stream` is unordered, do not infer any group element order.
3. **Key iteration order in the `Map`:** Default `groupingBy` provides no guarantee; if you need deterministic iteration, choose `TreeMap` or sort entries before presenting them.

A collector using `TreeMap::new` makes key ordering explicit at collection time. `LinkedHashMap::new` fits applications that want to iterate in key insertion order, typically combined with a sequential `Stream` having a deterministic input order.

**Do not assume the result is always mutable:** Java documentation makes no specific guarantees about the mutability of the `Map`/`List` returned by `Collectors.groupingBy` or `Collectors.toList`. When you need a concrete mutable `List`, choose `Collectors.toCollection(ArrayList::new)`; when you need an unmodifiable `List`, use `Collectors.toUnmodifiableList()` (Java 10+) if elements are non-null. If you need immutability for both the `Map` and its inner `List`s, you must freeze each `List` and then create an unmodifiable `Map`; `Map.copyOf` only creates an unmodifiable outer `Map` layer and does not automatically make nested `List`s unmodifiable.

Note: `Stream.toList()` and `Collectors.toList()` are **two different APIs**. `Stream.toList()` (Java 16+) returns an unmodifiable `List`, whereas `Collectors.toList()` makes no such mutability commitment.

## 8. groupingBy and groupingByConcurrent in parallel processing

Standard `groupingBy` is **not a concurrent collector**. A parallel stream can still use it; Java creates and combines intermediate grouping results. The step of merging `Map`s by key can be costly.

~~~java
Map<String, List<Order>> grouped = orders.parallelStream()
        .collect(Collectors.groupingBy(Order::city));
~~~

This is a snippet from Section 3. The result is still a regular `Map` type; using `parallelStream` does not turn the `Map` into a `ConcurrentMap` and does not allow arbitrary concurrent modifications from multiple threads.

When data is large, preserving encounter order is unnecessary, and concurrent collection is genuinely beneficial, you may consider:

~~~java
ConcurrentMap<K, List<T>> grouped =
        source.parallelStream()
                .collect(Collectors.groupingByConcurrent(classifier));
~~~

This is a **generic signature template**; replace `T`, `K`, `source`, and `classifier` with actual types and variables. `groupingByConcurrent` returns a **concurrent, unordered Collector** and the result is a `ConcurrentMap`. Element ordering within each group's `List` is not guaranteed; the returned `List`s are **not guaranteed by the API to be thread-safe** for arbitrary concurrent application writes after `collect` finishes.

### Runnable example: parallel grouping by string length

File **GroupingByConcurrentDemo.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class GroupingByConcurrentDemo {
    public static void main(String[] args) {
        List<String> words = List.of(
                "cat", "dog", "owl", "java", "code", "stream"
        );

        ConcurrentMap<Integer, List<String>> byLength =
                words.parallelStream()
                        .collect(Collectors.groupingByConcurrent(
                                String::length
                        ));

        byLength.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .forEach(entry -> System.out.println(
                        entry.getKey() + " -> " +
                        entry.getValue().stream().sorted().toList()
                ));
    }
}
~~~

Run:

~~~text
javac --release 17 GroupingByConcurrentDemo.java
java GroupingByConcurrentDemo
~~~

Output after **explicitly sorting** keys and elements of each group for printing:

~~~text
3 -> [cat, dog, owl]
4 -> [code, java]
6 -> [stream]
~~~

If the `sorted()` step is omitted, the order of the `List`s collected by `groupingByConcurrent` is not guaranteed. The stable output in this example is the result of the additional sorting step, not an ordering promise from `groupingByConcurrent`.

**Rule of thumb:** prefer `stream()` and `groupingBy` for normal cases. Only try `parallelStream` or `groupingByConcurrent` when the workload is sufficiently large, the classifier/downstream work fits, ordering is not a business requirement, and measurements on real data show a benefit. Nor does `ConcurrentMap` imply that all values inside are inherently safe for arbitrary concurrent operations.

## 9. Distinguishing groupingBy, toMap, and partitioningBy

| Scenario | Prefer | Difference |
|---|---|---|
| Multiple elements may share a key; want to keep a list | `groupingBy(classifier)` | Each key maps to multiple elements |
| Multiple elements may share a key; want count/sum | `groupingBy(classifier, downstream)` | Independent aggregation within each group |
| Each key must have a unique element | `toMap(keyMapper, valueMapper)` | On duplicate keys, the two-arg overload throws `IllegalStateException` |
| Duplicate keys with a clear merge rule | `toMap(keyMapper, valueMapper, mergeFunction)` | Produces one merged value according to policy |
| Split into exactly two true/false branches | `partitioningBy(predicate)` | Result always contains both `true` and `false` keys, even if one group is empty |

### Boolean grouping vs. Boolean partitioning

~~~java
Map<Boolean, List<Employee>> grouped = employees.stream()
        .collect(Collectors.groupingBy(Employee::active));

Map<Boolean, List<Employee>> partitioned = employees.stream()
        .collect(Collectors.partitioningBy(Employee::active));
~~~

Both snippets use `Employee` from Section 5. If all employees are active, `groupingBy` may contain only the `true` key; `partitioningBy` always contains both `true` and `false`, where `false` receives an empty list. When the UI always needs two groups ("active / inactive"), `partitioningBy` expresses intent more clearly.

### When is toMap appropriate?

If you need `Map<OrderId, Order>` where each `id` must be unique, `toMap` helps detect duplicate `id` data and forces the developer to decide how to handle it. `groupingBy` would produce `Map<OrderId, List<Order>>` and keep all duplicate-id records; this can mask uniqueness constraint errors if the business logic forbids duplicates.

## 10. Costs, common pitfalls, and verification

### Memory costs

- Default `groupingBy` retains all elements in group `List`s, so the data stored in the result grows with the number of elements `n`.
- `groupingBy` with `counting` or `summing` retains only the aggregated value per key, so aggregated data generally grows with the number of distinct keys `k`, plus `Map` overhead.
- Computational cost depends on the number of groups, hash/comparator computation, and the downstream. Do not assume parallel is faster by default, especially when merging many intermediate `Map`s.

### Pitfalls to avoid

1. **Wrong key choice:** grouping by unnormalized names when business logic treats "Java" and "JAVA" as the same.
2. **Classifier returning null:** relies on unguaranteed support and risks `NullPointerException`; use a meaningful substitute key.
3. **Relying on HashMap order:** getting the expected output across a few runs does not prove an ordering guarantee.
4. **Using mutable keys:** modifying key fields after `collect` breaks reliable `Map` lookups.
5. **Confusing downstream filtering with filter before groupingBy:** one can retain empty groups, while the other drops the group completely.
6. **Confusing Collectors.toList with Stream.toList:** they have different mutability contracts.
7. **Putting side effects in the classifier:** external counters, randomness, I/O operations, or updating shared `Map`s make results unstable and hard to optimize.
8. **Confusing groupingByConcurrent with ordered data:** this collector is unordered; sort afterward if stable display is needed.
9. **Wrong numeric collector:** `summingInt` can overflow `int`, while `averagingInt` returns `double` with floating-point precision limits.
10. **Ignoring missing groups:** `get(key)` can return `null`; use `getOrDefault` or check key containment before querying further.

### How to self-verify

- Run on empty input, a single element, multiple elements with duplicate keys, and unnormalized keys.
- Compare against a simple loop: iterate each element, compute the key, update a `Map` or per-key sum. Both approaches must yield the same set of keys and values according to business rules.
- Test the classifier on the same element multiple times: the key must be stable.
- If using a filtering downstream, test a group whose elements all fail the condition to verify whether it still appears with an empty result.
- If adding `parallelStream`/`groupingByConcurrent`, compare group **contents** after normalizing order, rather than relying on incidental order of the `Map` or concurrent `List`s.
- If using object keys, test `equals`/`hashCode` (or `Comparator` for `TreeMap`) and ensure keys are never mutated while used in the `Map`.

## 11. Self-check exercises

**Exercise 1.** Given `List<String> = ["JAVA", "java", "Go", "go", "Rust"]`, write a classifier to count elements by case-insensitive name.

*Guidance:* `name -> name.toLowerCase(Locale.ROOT)`, combined with `Collectors.counting()`. The key-value pairs are `java=2`, `go=2`, `rust=1`; if you need to print in key order, provide a `TreeMap` or sort afterward.

**Exercise 2.** Given a list of orders `(city, amount)`, create a `Map<String, Integer>` of total `amount` by `city` without retaining all `Order` objects.

*Guidance:* `groupingBy(Order::city, summingInt(Order::amount))`.

**Exercise 3.** Given employees by team, the result must include every team that has employees, but display only active employee names. Should you use `filter` before `groupingBy` or downstream `filtering`?

*Guidance:* Downstream `Collectors.filtering` with `Collectors.mapping`, because a team with only inactive employees must still appear with an empty list. Remember that `filtering` is a Java 9+ API.

**Exercise 4.** Why does using `mapFactory` `TreeMap::new` not automatically sort elements inside each group's `List` by name?

*Guidance:* `TreeMap` only governs **key** ordering. To sort elements within each group, use an appropriate downstream, `sorted` before `collect` when meaningful, or sort the values after collection.

**Exercise 5.** Does `groupingByConcurrent` guarantee that result `List`s always preserve input element order?

*Guidance:* No. It is a concurrent and unordered collector. If encounter order is required, use an order-preserving strategy; do not treat incidental ordering from one run as an API contract.

## 12. Project adoption checklist

Before using `groupingBy`, answer:

1. What is `T`, what key `K` identifies each group, and does the key have clear business meaning?
2. Do we need `List<T>` or only count, sum, max, or transformed data?
3. Is the classifier stateless, non-interfering, returning non-null and stable keys?
4. Do keys have proper `equals`/`hashCode`/`Comparator` and avoid state mutation after `collect`?
5. Do we need sorted keys, element order within groups, or a specific `Map` implementation?
6. Must empty groups appear in reports? Should filtering happen before or after grouping?
7. Which of `groupingBy`, `groupingByConcurrent`, `partitioningBy`, or `toMap` accurately expresses the data relationship?
8. Are numeric types for counts/sums/averages safe from overflow or precision loss?
9. Have we tested empty input, duplicate keys, missing keys, unnormalized data, and compared sequential/parallel results where needed?

## Maintained API references

- Oracle Java SE 25, Collectors: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html
- Oracle Java SE 25, Stream package: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- Oracle Java SE 25, Function: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html
- Oracle Java SE 25, Map: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html

The core concepts — classifier choosing keys, downstream computing each group's value, `groupingBy` overloads, safe state rules, and parallel collector semantics — remain current practical knowledge for Java Streams.
