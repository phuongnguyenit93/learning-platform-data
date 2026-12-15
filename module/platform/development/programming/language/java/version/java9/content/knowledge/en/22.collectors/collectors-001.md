# `Collectors.filtering` in Grouped Collection

Starting in Java 9, `Collectors.filtering` lets you place a filter condition **inside another collector**. It is a downstream collector: each element passed to the outer collector is tested by a `Predicate`, and only matching elements are forwarded to the final downstream collector.

The most important distinction appears when combining it with `Collectors.groupingBy`. If you filter the stream before grouping, a group whose elements are all rejected disappears from the result. If you place `Collectors.filtering` inside `groupingBy`, the group still exists when it has source elements, while all of its elements failing the condition produce an empty collection result, such as an empty list or a count of 0.

## 1. Syntax and Role

```java
Collectors.filtering(predicate, downstream)
```

- `predicate`: the condition that decides whether an element is forwarded.
- `downstream`: the collector that continues accumulating the elements passing the condition, such as `toList()`, `toSet()`, `counting()`, `mapping(...)`, or another collector.
- Result: a `Collector` that can be nested inside `groupingBy`, `partitioningBy`, or another collector that supports a downstream collector.

`Collectors.filtering` is not a terminal operation and does not create a collection on its own. It defines how an outer collector forwards each element to a downstream collector. Execution happens when the pipeline is terminated with `collect(...)`.

## 2. Why Is Filtering Needed Downstream?

Suppose you have a list of employees across multiple departments. You want to group by department and keep only employees with a salary of 60,000 or higher.

Input data:

| Employee | Department | Salary | Meets condition? |
| --- | --- | ---: | --- |
| An | Engineering | 90,000 | Yes |
| Binh | Engineering | 50,000 | No |
| Chi | Sales | 55,000 | No |
| Dung | Sales | 48,000 | No |
| Ha | Support | 65,000 | Yes |

The `Sales` department has input data, but no employee meets the condition. There are two ways to write this, and they produce different results.

### Filtering the Stream Before Grouping

```java
Map<String, List<String>> result = employees.stream()
    .filter(employee -> employee.getSalary() >= 60000)
    .collect(Collectors.groupingBy(
        Employee::getDepartment,
        TreeMap::new,
        Collectors.mapping(Employee::getName, Collectors.toList())
    ));
```

Here `filter` removes Binh, Chi, and Dung from the stream before `groupingBy` sees them. Because no Sales employees enter the grouping collector, the `Sales` key is not created.

Result:

```text
{Engineering=[An], Support=[Ha]}
```

### Placing Filtering Inside groupingBy

```java
Map<String, List<String>> result = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::getDepartment,
        TreeMap::new,
        Collectors.filtering(
            employee -> employee.getSalary() >= 60000,
            Collectors.mapping(Employee::getName, Collectors.toList())
        )
    ));
```

`groupingBy` classifies each employee by department first. After a group is created, the downstream `filtering` collector only forwards employees meeting the condition to `mapping` and `toList`. The Sales group is still created because the original stream had employees belonging to Sales; after filtering, that group's list is empty.

Result:

```text
{Engineering=[An], Sales=[], Support=[Ha]}
```

This is the core difference: downstream filtering preserves the information that a group appeared in the source data, even when none of the group's elements are accepted.

## 3. Which Elements Create a Group?

With `groupingBy(classifier, downstream)`, the classifier is applied to the input elements to determine the group. The downstream collector processes the elements of each group afterward.

When using `filtering` as the downstream collector:

1. A source element is classified into a group based on the classifier.
2. The corresponding group is created or looked up.
3. The predicate of `filtering` is tested for that element.
4. If the predicate returns `true`, the element is forwarded to the inner downstream collector.
5. If the predicate returns `false`, the element is not accumulated, but the already created group is preserved.

This comes with an important limitation: `filtering` does not create a key for a group that **has no elements at all in the source**. For example, if the list contains no employees belonging to `Marketing`, `groupingBy` cannot infer that a `Marketing` key needs to be added. If a complete category list is required including groups with no source data, those categories must be supplied from a separate configuration source or initialized/merged into the result according to business rules.

## 4. Choosing the Right Downstream Collector

`Collectors.filtering` can be combined with many different collectors. The predicate decides which elements are accepted; the downstream collector decides how the accepted elements are aggregated.

### Collecting into a List

```java
Map<String, List<Employee>> eligibleByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::getDepartment,
        Collectors.filtering(
            employee -> employee.getSalary() >= 60000,
            Collectors.toList()
        )
    ));
```

Each key maps to a list of eligible employees. A group with source data but no eligible employees will have an empty list.

### Counting Matching Elements

```java
Map<String, Long> eligibleCountByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::getDepartment,
        Collectors.filtering(
            employee -> employee.getSalary() >= 60000,
            Collectors.counting()
        )
    ));
```

With the sample data, the result has counts of `1` for Engineering, `0` for Sales, and `1` for Support. This approach is useful when you need to report counts per group while still keeping groups with a matching count of 0.

### Transforming Elements Before Collecting

You can nest `mapping` inside `filtering` to collect only one attribute of the matching elements:

```java
Collectors.filtering(
    employee -> employee.getSalary() >= 60000,
    Collectors.mapping(Employee::getName, Collectors.toSet())
)
```

This collector filters employees by salary, maps accepted employees to their names, and collects the names into a `Set`. You can replace `toSet()` with `toList()`, `joining(...)`, `summarizingInt(...)`, or another appropriate downstream collector.

### Combining with partitioningBy

`filtering` can also be used as the downstream collector of `partitioningBy`:

```java
Map<Boolean, List<Employee>> result = employees.stream()
    .collect(Collectors.partitioningBy(
        employee -> employee.getDepartment().equals("Engineering"),
        Collectors.filtering(
            employee -> employee.getSalary() >= 60000,
            Collectors.toList()
        )
    ));
```

In this example, `partitioningBy` splits the source into two groups by the department condition; the downstream `filtering` collector further filters each group by salary. The `partitioningBy` collector returns both `true` and `false` Boolean keys, even if one side has no elements passing the downstream condition.

## 5. Complete Example Runnable on Java 9 or Later

The example below uses `TreeMap` so the output displays in a deterministic key order, while comparing filtering before grouping with downstream filtering.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class Main {
    static final class Employee {
        private final String name;
        private final String department;
        private final int salary;

        Employee(String name, String department, int salary) {
            this.name = name;
            this.department = department;
            this.salary = salary;
        }

        String getName() {
            return name;
        }

        String getDepartment() {
            return department;
        }

        int getSalary() {
            return salary;
        }
    }

    public static void main(String[] args) {
        List<Employee> employees = Arrays.asList(
            new Employee("An", "Engineering", 90000),
            new Employee("Binh", "Engineering", 50000),
            new Employee("Chi", "Sales", 55000),
            new Employee("Dung", "Sales", 48000),
            new Employee("Ha", "Support", 65000)
        );

        Map<String, List<String>> groupedWithFiltering = employees.stream()
            .collect(Collectors.groupingBy(
                Employee::getDepartment,
                TreeMap::new,
                Collectors.filtering(
                    employee -> employee.getSalary() >= 60000,
                    Collectors.mapping(Employee::getName, Collectors.toList())
                )
            ));

        Map<String, List<String>> groupedAfterStreamFilter = employees.stream()
            .filter(employee -> employee.getSalary() >= 60000)
            .collect(Collectors.groupingBy(
                Employee::getDepartment,
                TreeMap::new,
                Collectors.mapping(Employee::getName, Collectors.toList())
            ));

        System.out.println(groupedWithFiltering);
        System.out.println(groupedAfterStreamFilter);
        System.out.println(groupedWithFiltering.get("Sales").size());
    }
}
```

Save to `Main.java`, compile, and run with JDK 9 or later:

```bash
javac --release 9 Main.java
java Main
```

Exact stdout:

```text
{Engineering=[An], Sales=[], Support=[Ha]}
{Engineering=[An], Support=[Ha]}
0
```

The example shows that downstream filtering preserves the Sales key and produces an empty list, whereas filtering the stream before grouping causes the Sales key to disappear. The last line confirms that the Sales list in the downstream result has size `0`.

## 6. Usage Notes

- `Collectors.filtering` has been available since Java 9. When compiling with `javac --release 8`, this API is not present in the selected platform API; code must target Java 9 or later.
- The predicate only filters elements forwarded to the downstream collector. It does not modify the source stream and does not create group keys on its own.
- If you want a group to exist when all of its source elements are rejected, place `filtering` inside the grouping collector. If you want a group to disappear when no elements match, you can filter the stream before grouping.
- If you also need groups that have no source elements at all, you must provide the full group catalog and combine it with the grouping result; downstream filtering cannot create those keys on its own.
- Choose the downstream collector according to the desired result: `toList`/`toSet` to collect elements, `counting` to count, `mapping` to transform data types before collecting, or an appropriate aggregate collector.
- The predicate should be non-interfering with the source and should not rely on mutable external state. Avoid modifying the collection being streamed or causing side effects inside the predicate.
- With parallel streams, use a stateless predicate and an appropriate downstream collector; do not manually update a shared `ArrayList` or `HashMap` from the predicate.
- Do not confuse `Collectors.filtering` with `Stream.filter`: one is a downstream collector, while the other is an intermediate operation on a stream.

## 7. Common Mistakes

1. **Placing `filter` before `groupingBy` while still expecting empty groups to appear.** When all elements of a group are filtered out of the source, `groupingBy` receives no elements to create the key. Use downstream `Collectors.filtering` if you need to keep that group.
2. **Assuming `filtering` pre-creates every possible group.** It only preserves groups that had elements pass through the classifier. Group categories that do not appear in the source must be added separately.
3. **Mixing up the parameter order.** `filtering` takes the predicate first and the downstream collector second.
4. **Omitting the downstream collector.** `filtering` does not decide on its own whether the result is a list, set, or count; you must provide the inner collector.
5. **Using the wrong data type when assigning the result.** The map's value type depends on the downstream collector. `toList()` returns a list, `counting()` returns a `Long`, and `mapping(..., toSet())` returns a set.
6. **Assuming an empty group is always null.** With downstream `toList`, a group that exists with no matching elements will have an empty list; with `counting`, the result is `0L`.
7. **Using a predicate with side effects.** A collector may execute in parallel; a predicate with mutable state can yield nondeterministic results or cause race conditions.

## 8. Takeaways

1. `Collectors.filtering` is a downstream collector introduced in Java 9.
2. Its syntax is `Collectors.filtering(predicate, downstream)`.
3. When nested inside `groupingBy`, groups with source data are preserved even if all of their elements are rejected by the predicate.
4. Filtering with `Stream.filter` before grouping can cause groups with no remaining elements to disappear.
5. `filtering` does not create keys for groups that do not appear in the source at all.
6. The downstream collector determines how data is collected: list, set, count, mapping, or another aggregation.
7. Use a stateless, non-interfering predicate and choose the filtering approach based on whether empty groups should be kept or dropped.