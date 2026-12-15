# Combining groupingBy, partitioningBy, and Nested Collectors in Java Streams

The Java Stream API provides collectors to aggregate data by groups. `Collectors.groupingBy` groups elements by a key, `Collectors.partitioningBy` splits elements by a boolean condition, and downstream collectors let you further count, compute, map, or group directly within each group.

When combining collectors, a single pipeline can produce results such as employee counts per department, active headcounts within each department, unique skill sets per group, or multi-level Map structures. Choosing the right collector directly expresses the desired data structure and avoids nested loops with manually managed state.

## 1. Collector and the Role of collect()

A `Collector<T, A, R>` describes how elements of type `T` are accumulated into an intermediate container of type `A`, and then finished into a result of type `R`. Streams use collectors through the terminal operation `collect()`:

~~~java
R result = stream.collect(collector);
~~~

Standard collectors are provided in `java.util.stream.Collectors`. Commonly used factory methods:

- `toList()`, `toSet()`, `toCollection(...)`: gather elements into a collection.
- `counting()`: count elements.
- `summingInt(...)`, `averagingInt(...)`, `summarizingInt(...)`: aggregate integer values.
- `minBy(...)`, `maxBy(...)`: find the minimum or maximum element according to a Comparator.
- `mapping(...)`: transform elements before passing them to a downstream collector.
- `filtering(...)`: forward only elements matching a predicate to a downstream collector.
- `flatMapping(...)`: map each element to a Stream and flatten it before collecting.
- `collectingAndThen(...)`: apply a finishing step after a downstream collector.
- `groupingBy(...)` and `partitioningBy(...)`: group and partition elements.

A collector can accept another collector as a downstream argument. This composition pattern is commonly referred to as a downstream or nested collector.

## 2. groupingBy: Grouping by Key

Simple form:

~~~java
Map<K, List<T>> result = stream.collect(
    Collectors.groupingBy(classifier)
);
~~~

The classifier is a function that extracts a group key from each element. All elements sharing the same key are placed into the same list.

Example:

~~~java
Map<String, List<Employee>> byDepartment = employees.stream()
    .collect(Collectors.groupingBy(Employee::department));
~~~

If the data has Engineering, Sales, and Support departments, the result is a Map with each department as a key and the corresponding list of employees as its value.

### Choosing a Downstream Collector and Map Type

There are three main overloads:

~~~java
groupingBy(classifier)
groupingBy(classifier, downstream)
groupingBy(classifier, mapFactory, downstream)
~~~

- The one-argument form defaults to collecting each group into a `List<T>`.
- The two-argument form lets you choose how elements within each group are aggregated.
- The three-argument form also lets you choose the type of Map holding the groups.

Example counting employees per department:

~~~java
Map<String, Long> countByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.counting()
    ));
~~~

Example using `TreeMap` to sort department keys:

~~~java
Map<String, Long> countByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        TreeMap::new,
        Collectors.counting()
    ));
~~~

The Map created by the default overload makes no guarantee on concrete type or key iteration order. When you need deterministic key order in natural order, use `TreeMap::new`. If you need a specific Map type for an API contract, supply the appropriate map factory.

The classifier must not return null: the current `groupingBy` rejects null keys and throws `NullPointerException`. If the grouping field may be null, normalize the key before grouping, for example using an explicit sentinel string like `"UNKNOWN"`, or filter and handle records with missing data according to business rules.

## 3. partitioningBy: Splitting into Two Groups, true and false

`partitioningBy` uses a predicate to split all elements into two groups:

~~~java
Map<Boolean, List<Employee>> byActiveStatus = employees.stream()
    .collect(Collectors.partitioningBy(Employee::active));
~~~

Unlike `groupingBy`, the keys are only the two boolean values: `true` and `false`. A `partitioningBy` result always contains both keys, even when one side has no elements.

It can be combined with a downstream collector:

~~~java
Map<Boolean, Long> countByActiveStatus = employees.stream()
    .collect(Collectors.partitioningBy(
        Employee::active,
        Collectors.counting()
    ));
~~~

The result is the count of elements satisfying the condition and the count of elements not satisfying it. Use `partitioningBy` when the question is truly a two-way split. If you need to classify into multiple values such as department, order type, or status, use `groupingBy`.

## 4. Downstream Collectors: Aggregating Directly Within Each Group

The downstream collector runs independently on the elements of each group. This lets you build a Map whose values are counts, sums, averages, sets, or transformed results.

### Counting Elements: counting()

~~~java
Map<String, Long> counts = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.counting()
    ));
~~~

The result type is `Map<String, Long>`. `counting()` returns `Long`, not `Integer`.

### Computing Sums, Averages, and Statistics

~~~java
import java.util.IntSummaryStatistics;

Map<String, Integer> salaryTotals = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.summingInt(Employee::salary)
    ));

Map<String, Double> salaryAverages = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.averagingInt(Employee::salary)
    ));

Map<String, IntSummaryStatistics> salaryStats = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.summarizingInt(Employee::salary)
    ));
~~~

`IntSummaryStatistics` provides count, sum, min, average, and max. Use summarizing when you need multiple statistics in a single aggregation pass.

### Transforming Before Collecting: mapping()

`mapping(mapper, downstream)` transforms each element and passes the result to the downstream collector:

~~~java
Map<String, Set<String>> namesByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::name,
            Collectors.toSet()
        )
    ));
~~~

Here, groups are still determined by department, while the collected content consists of names rather than whole `Employee` objects.

If you need deterministic element order, use `toCollection(TreeSet::new)` instead of `toSet()`. The `toSet()` API does not guarantee a concrete Set type or iteration order.

### Filtering Within Each Group: filtering()

`Collectors.filtering(predicate, downstream)` was added in Java 9. It forwards only elements satisfying the condition to the downstream collector.

~~~java
Map<String, Long> activeCountByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.counting()
        )
    ));
~~~

Important difference between downstream filtering and `stream.filter(...)` before grouping:

- `stream.filter(Employee::active).collect(groupingBy(...))`: a group appears only if it has at least one active employee.
- `groupingBy(..., filtering(Employee::active, counting()))`: a group still appears if the department had input employees, even when all are inactive; that group's count is 0.

Which approach to choose depends on whether the result needs to retain groups that have no elements satisfying the condition.

### Flattening Child Data: flatMapping()

`flatMapping(mapper, downstream)` was added in Java 9. The mapper returns a Stream for each element; the inner Streams are flattened and their elements are passed to the downstream collector.

~~~java
Map<String, Set<String>> skillsByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.flatMapping(
            employee -> employee.skills().stream(),
            Collectors.toCollection(TreeSet::new)
        )
    ));
~~~

For example, each employee has a list of skills. The result gathers the skills of all employees in the department into a deduplicated, ordered set.

### Finishing the Result: collectingAndThen()

`collectingAndThen(downstream, finisher)` runs the downstream collector first and then applies the finisher function to the downstream result:

~~~java
Map<String, List<Employee>> immutableGroups = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.collectingAndThen(
            Collectors.toList(),
            List::copyOf
        )
    ));
~~~

The example above creates an unmodifiable list copy for each group. Note that this is shallow immutability of the list; if the elements inside are mutable objects, they can still change. For deep immutability, both the elements and any nested objects must be designed as immutable.

### Finding the Maximum or Minimum Element in Each Group

~~~java
Map<String, Optional<Employee>> highestPaidByDepartment =
    employees.stream().collect(Collectors.groupingBy(
        Employee::department,
        Collectors.maxBy(
            Comparator.comparingInt(Employee::salary)
        )
    ));
~~~

Downstream `maxBy` returns `Optional<Employee>`, because the collector's contract represents the case where there are no elements. In ordinary `groupingBy`, each group is created from at least one element, yet `Optional` remains the result type defined by `maxBy`.

## 5. Multi-Level Composition: Nested groupingBy

You can nest `groupingBy` to create a multi-level Map. For example, grouping employees by department and then by active status:

~~~java
Map<String, Map<Boolean, Long>> countsByDepartmentAndStatus =
    employees.stream().collect(Collectors.groupingBy(
        Employee::department,
        TreeMap::new,
        Collectors.groupingBy(
            Employee::active,
            TreeMap::new,
            Collectors.counting()
        )
    ));
~~~

Result structure:

- Outer Map: key is department.
- Inner Map: key is boolean status.
- Leaf value: number of employees for that department and status combination.

You can nest `groupingBy` with `partitioningBy` when one classification level has exactly two branches:

~~~java
Map<String, Map<Boolean, Long>> byDepartmentAndActive =
    employees.stream().collect(Collectors.groupingBy(
        Employee::department,
        Collectors.partitioningBy(
            Employee::active,
            Collectors.counting()
        )
    ));
~~~

This nesting is useful when you want a two-level structure for lookups like `result.get("Engineering").get(true)`. However, avoid nesting too deeply if the result structure becomes hard to read. You can use a composite record key or a dedicated result class when that makes the model clearer.

## 6. Combining partitioningBy with groupingBy

You can partition all data first, and then group within each branch:

~~~java
Map<Boolean, Map<String, Long>> byActiveThenDepartment =
    employees.stream().collect(Collectors.partitioningBy(
        Employee::active,
        Collectors.groupingBy(
            Employee::department,
            TreeMap::new,
            Collectors.counting()
        )
    ));
~~~

The outer structure is `true/false`, and the inner structure is department. Compared to `groupingBy` followed by `partitioningBy`, reversing the nesting order changes the access structure and how the result is read. Choose the order based on the primary question the program needs to answer.

## 7. Runnable Java Example

The following example uses employee data to demonstrate `groupingBy`, `partitioningBy`, downstream `filtering`, `flatMapping`, nested `groupingBy`, and `collectingAndThen`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class NestedCollectorsExample {
    record Employee(
        String name,
        String department,
        boolean active,
        int salary,
        List<String> skills
    ) {}

    public static void main(String[] args) {
        List<Employee> employees = List.of(
            new Employee("Alice", "Engineering", true, 120,
                List.of("Java", "SQL")),
            new Employee("Bao", "Engineering", false, 90,
                List.of("Java", "Docker")),
            new Employee("Em", "Engineering", true, 130,
                List.of("Java", "Cloud")),
            new Employee("Chi", "Sales", true, 100,
                List.of("CRM", "SQL")),
            new Employee("Dung", "Sales", true, 110,
                List.of("CRM", "Java")),
            new Employee("Fai", "Support", false, 80,
                List.of("Helpdesk"))
        );

        Map<String, Long> departmentCounts = employees.stream()
            .collect(Collectors.groupingBy(
                Employee::department,
                TreeMap::new,
                Collectors.counting()
            ));
        System.out.println("counts=" + departmentCounts);

        Map<Boolean, Long> activeCounts = employees.stream()
            .collect(Collectors.partitioningBy(
                Employee::active,
                Collectors.counting()
            ));
        System.out.println("active=" + activeCounts.get(true));
        System.out.println("inactive=" + activeCounts.get(false));

        Map<String, Long> activeByDepartment = employees.stream()
            .collect(Collectors.groupingBy(
                Employee::department,
                TreeMap::new,
                Collectors.filtering(
                    Employee::active,
                    Collectors.counting()
                )
            ));
        System.out.println("active by department=" + activeByDepartment);

        Map<String, Set<String>> skillsByDepartment = employees.stream()
            .collect(Collectors.groupingBy(
                Employee::department,
                TreeMap::new,
                Collectors.flatMapping(
                    employee -> employee.skills().stream(),
                    Collectors.toCollection(TreeSet::new)
                )
            ));
        System.out.println("skills=" + skillsByDepartment);

        Map<String, Map<Boolean, Long>> nestedCounts = employees.stream()
            .collect(Collectors.groupingBy(
                Employee::department,
                TreeMap::new,
                Collectors.groupingBy(
                    Employee::active,
                    TreeMap::new,
                    Collectors.counting()
                )
            ));
        System.out.println("nested=" + nestedCounts);

        Map<String, List<Employee>> immutableGroups = employees.stream()
            .collect(Collectors.groupingBy(
                Employee::department,
                TreeMap::new,
                Collectors.collectingAndThen(
                    Collectors.toList(),
                    List::copyOf
                )
            ));
        System.out.println("engineering size="
            + immutableGroups.get("Engineering").size());
        try {
            immutableGroups.get("Engineering").add(employees.get(0));
        } catch (UnsupportedOperationException ex) {
            System.out.println("immutable list="
                + ex.getClass().getSimpleName());
        }
    }
}
~~~

Save the code in `NestedCollectorsExample.java`, then compile and run with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all NestedCollectorsExample.java
java NestedCollectorsExample
~~~

Exact stdout output:

~~~text
counts={Engineering=3, Sales=2, Support=1}
active=4
inactive=2
active by department={Engineering=2, Sales=2, Support=0}
skills={Engineering=[Cloud, Docker, Java, SQL], Sales=[CRM, Java, SQL], Support=[Helpdesk]}
nested={Engineering={false=1, true=2}, Sales={true=2}, Support={false=1}}
engineering size=3
immutable list=UnsupportedOperationException
~~~

Explanation:

1. `groupingBy(..., counting())` counts employees by department.
2. `partitioningBy(..., counting())` counts the active and inactive branches.
3. Downstream `filtering` keeps the Support group even though it has no active employees; the group's count is 0.
4. Downstream `flatMapping` extracts skills from each employee's sublist and gathers them into a `TreeSet`, deduplicating and sorting them.
5. Nested `groupingBy` builds a Map of department -> active status -> count. Groups contain only statuses that appeared in that department's data.
6. `collectingAndThen(..., List::copyOf)` converts the resulting list into an unmodifiable list; calling `add` throws `UnsupportedOperationException`.

## 8. Other Useful Collectors

### teeing(): Running Two Downstream Collectors on the Same Data

Since Java 12, `Collectors.teeing(downstream1, downstream2, merger)` lets you collect the same stream using two collectors and combine the two results:

~~~java
record SalarySummary(long count, double average) {}

SalarySummary summary = employees.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.averagingInt(Employee::salary),
        SalarySummary::new
    )
);
~~~

When you need statistics per department, you can place `teeing` as the downstream collector of `groupingBy`. This combines multiple results without traversing the source Stream twice.

### collectingAndThen Combined with groupingBy

Use this when each group needs a specific finishing step, such as an unmodifiable list, a formatted value, or a transformed structure after collection. The finisher runs after the downstream collector for each group.

### summarizingInt Instead of Multiple Aggregation Passes

If you need count, sum, min, average, and max of the same numeric field, `summarizingInt` returns `IntSummaryStatistics`. This is usually clearer than writing separate pipelines just to compute each metric.

## 9. Notes on Nulls, Ordering, and Performance

### Null Group Keys

`groupingBy` does not accept null keys. Normalize the grouping value before calling the collector:

~~~java
import java.util.Objects;
import java.util.function.Function;

Function<Employee, String> safeDepartment = employee ->
    Objects.requireNonNullElse(employee.department(), "UNKNOWN");
~~~

Then use `groupingBy(safeDepartment)`. Choose a fallback value appropriate for the business domain and ensure it cannot be confused with an actual department.

### Null Elements and Downstream Collectors

Different collectors have different contracts regarding null. For example, some collectors like `toList()` can retain null, whereas collectors using a comparator or mapper may fail depending on the implementation. Do not assume `groupingBy` automatically strips null elements. Validate the data source or filter nulls before collecting if business rules require it.

### Map Order and Element Order

`groupingBy` by default makes no guarantees on Map type or key order. `toSet()` makes no guarantee on element order. If explicit ordering is required, choose `TreeMap`, `TreeSet`, or an appropriate collection via the map factory and downstream collector.

### Parallel Streams

`groupingBy` can be used with parallel streams, but merging intermediate Maps can be costly when there are many groups. When ordering does not matter and the problem fits concurrent updates, consider `groupingByConcurrent`. Concurrent collectors have constraints on ordering and downstream collectors; measure performance with real data before choosing.

Do not assume a parallel stream is always faster. Work-splitting overhead, result-merging costs, data size, and key distribution all affect performance.

## 10. Choosing a Collector by Requirement

| Requirement | Appropriate Collector |
|---|---|
| Group elements into lists by key | `groupingBy(key)` |
| Count elements in each group | `groupingBy(key, counting())` |
| Split into two groups by condition | `partitioningBy(predicate)` |
| Split in two and count each side | `partitioningBy(predicate, counting())` |
| Extract another field to collect | `groupingBy(key, mapping(mapper, downstream))` |
| Filter within each group while keeping groups with input data | `groupingBy(key, filtering(predicate, downstream))` |
| Gather elements from child collections/Streams | `groupingBy(key, flatMapping(mapper, downstream))` |
| Group across multiple levels | `groupingBy(key1, groupingBy(key2, downstream))` |
| Produce an unmodifiable result after collecting | `collectingAndThen(downstream, finisher)` |
| Compute two results and merge them | `teeing(downstream1, downstream2, merger)` |

## 11. Common Mistakes

- **Using `groupingBy` when you only need a two-way split:** `partitioningBy` expresses intent more clearly and guarantees both `true`/`false` keys are present.
- **Confusing `mapping` with `flatMapping`:** `mapping` produces one result per element; `flatMapping` flattens multiple elements from an inner Stream.
- **Using `stream.filter` before grouping when empty groups still need to be kept:** use downstream `filtering` so groups are still created with an empty result or a count of 0.
- **Assuming default `groupingBy` returns `HashMap` or `TreeMap`:** the API makes no guarantee on concrete Map type; pass a map factory if needed.
- **Assuming `toSet` preserves order:** use `TreeSet` or an explicitly ordered collection if ordering is a requirement.
- **Forgetting the return type of `counting()`:** the result is `Long`.
- **Nesting collectors too deeply:** multi-level Map structures can become hard to read; consider a record or dedicated result class.
- **Using `groupingBy` with null keys:** normalize or handle missing data before grouping.
- **Assuming `parallelStream` is always faster:** measure performance and consider the cost of merging groups.

## 12. Official References

- [Collectors — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): contracts of `groupingBy`, `partitioningBy`, and downstream collectors.
- [Stream — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `collect`, parallel streams, and pipeline characteristics.
- [Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): details on language and library changes across releases.
- [Dev.java — Stream API](https://dev.java/learn/api/streams/): current guide on Stream pipelines and Collectors.