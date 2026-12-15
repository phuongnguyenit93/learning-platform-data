# Retaining Groups with Empty Results When Business Requirements Demand It

When aggregating data by group, there are cases where a group must still appear in a report even if none of its elements satisfy the condition. Starting in Java 9, `Collectors.filtering` lets you place a filter condition inside the downstream collector of `groupingBy`. As a result, a group that appeared in the source data is still created and has an empty result if all of its elements are rejected by the condition.

The key difference is where the filter is placed. If you call `Stream.filter` before `groupingBy`, a group with no remaining elements after filtering disappears from the Map. If you filter in the downstream collector, `groupingBy` still sees the original elements and creates the key for that group.

## 1. The Problem When Filtering Before Grouping

Suppose an employee report keeps only people with a salary of 100,000 or more. The HR department has employees in the source data, but none meet the threshold.

~~~java
Map<Department, List<Employee>> result = employees.stream()
        .filter(employee -> employee.salary() >= 100_000)
        .collect(Collectors.groupingBy(Employee::department));
~~~

After the `filter` step, no HR employees remain in the Stream. Because `groupingBy` only groups the elements it receives, the HR key is not created. When reading the Map, the application cannot easily distinguish between "a group that had data but no matching results" and "a group that never appeared in the data at all."

If the report requirements call for keeping groups that had source data with an empty result, place the filter condition in the downstream collector.

## 2. Collectors.filtering

Java 9 introduced the factory method:

~~~java
Collectors.filtering(
        Predicate<? super T> predicate,
        Collector<? super T, A, R> downstream
)
~~~

This collector takes a predicate and a downstream collector. Each element passed to it is tested; if the predicate returns `true`, the element is forwarded to the downstream collector. If the predicate returns `false`, the element is skipped at that collection step.

Combining with `groupingBy`:

~~~java
Map<Department, List<Employee>> result = employees.stream()
        .collect(Collectors.groupingBy(
                Employee::department,
                Collectors.filtering(
                        employee -> employee.salary() >= 100_000,
                        Collectors.toList()
                )
        ));
~~~

Processing flow:

1. `groupingBy` receives each employee and determines the department.
2. The corresponding group is created when the first element of that department arrives.
3. Downstream `filtering` tests the employee.
4. Only employees meeting the condition are added to the List.

If HR has employees in the source but none meet the threshold, the HR key still exists and its value is an empty List.

## 3. Comparing Results

Suppose the data has the following groups:

| Department | Source employees | Matching employees |
|---|---:|---:|
| ENGINEERING | 2 | 1 |
| HR | 1 | 0 |
| SALES | 2 | 1 |
| SUPPORT | 0 | 0 |

Results:

| Approach | ENGINEERING | HR | SALES | SUPPORT |
|---|---|---|---|---|
| `filter(...).groupingBy(...)` | Has 1 element | Key does not exist | Has 1 element | Key does not exist |
| `groupingBy(..., filtering(...))` | Has 1 element | Key has empty List | Has 1 element | Key does not exist |

Downstream `filtering` preserves groups that had at least one source element, even when no element passes the predicate. It cannot create keys on its own for groups completely absent from the source, such as SUPPORT.

## 4. Runnable Example with Java 17+

Create file **GroupingWithEmptyGroupsDemo.java**:

~~~java
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.function.Predicate;
import java.util.stream.Collectors;

import static java.util.stream.Collectors.filtering;
import static java.util.stream.Collectors.groupingBy;

public class GroupingWithEmptyGroupsDemo {
    enum Department {
        ENGINEERING, HR, SALES, SUPPORT
    }

    record Employee(String name, Department department, int salary) {
    }

    public static void main(String[] args) {
        List<Employee> employees = List.of(
                new Employee("An", Department.ENGINEERING, 120_000),
                new Employee("Binh", Department.ENGINEERING, 90_000),
                new Employee("Chi", Department.HR, 70_000),
                new Employee("Dung", Department.SALES, 110_000),
                new Employee("Em", Department.SALES, 80_000)
        );

        Predicate<Employee> eligible =
                employee -> employee.salary() >= 100_000;

        Map<Department, List<Employee>> grouped = employees.stream()
                .collect(groupingBy(
                        Employee::department,
                        filtering(eligible, Collectors.toList())
                ));

        for (Department department : Department.values()) {
            if (grouped.containsKey(department)) {
                System.out.println(department + ": " + grouped.get(department));
            }
        }

        System.out.println("SUPPORT present: "
                + grouped.containsKey(Department.SUPPORT));

        Map<Department, Long> eligibleCounts = employees.stream()
                .collect(groupingBy(
                        Employee::department,
                        filtering(eligible, Collectors.counting())
                ));

        System.out.println("HR eligible count: " + eligibleCounts.get(Department.HR));

        Map<Department, List<Employee>> filteredBeforeGrouping = employees.stream()
                .filter(eligible)
                .collect(groupingBy(Employee::department));

        System.out.println("HR present after upstream filter: "
                + filteredBeforeGrouping.containsKey(Department.HR));

        Map<Department, List<Employee>> completeReport =
                new EnumMap<>(Department.class);

        for (Department department : Department.values()) {
            completeReport.put(
                    department,
                    grouped.getOrDefault(department, List.of())
            );
        }

        System.out.println("complete SUPPORT: "
                + completeReport.get(Department.SUPPORT));
    }
}
~~~

Compile and run:

~~~bash
javac GroupingWithEmptyGroupsDemo.java
java GroupingWithEmptyGroupsDemo
~~~

Stdout output:

~~~text
ENGINEERING: [Employee[name=An, department=ENGINEERING, salary=120000]]
HR: []
SALES: [Employee[name=Dung, department=SALES, salary=110000]]
SUPPORT present: false
HR eligible count: 0
HR present after upstream filter: false
complete SUPPORT: []
~~~

HR is present in the source, so downstream filtering keeps the HR key with an empty List. SUPPORT has no employees in the source, so `groupingBy` does not create its key. The final block builds a new `EnumMap` from the enum catalog to fill in every missing department with an empty List. This is a separate step driven by the business catalog.

## 5. Other Downstream Collectors

`Collectors.filtering` can wrap many collectors, not just `toList()`.

**Counting matching elements:**

~~~java
Map<Department, Long> counts = employees.stream()
        .collect(Collectors.groupingBy(
                Employee::department,
                Collectors.filtering(
                        employee -> employee.salary() >= 100_000,
                        Collectors.counting()
                )
        ));
~~~

The HR group still exists with a value of `0L`.

**Mapping elements to names before collecting:**

~~~java
Map<Department, List<String>> names = employees.stream()
        .collect(Collectors.groupingBy(
                Employee::department,
                Collectors.filtering(
                        employee -> employee.salary() >= 100_000,
                        Collectors.mapping(
                                Employee::name,
                                Collectors.toList()
                        )
                )
        ));
~~~

Downstream `mapping` turns each `Employee` into a `String` and places it into the List. A group with no matching elements still has an empty List.

You can use downstream `toSet()`, `summarizingInt()`, or other aggregate collectors if the data types and reporting requirements fit.

## 6. When Do You Need to Add Empty Groups Manually?

Distinguish two cases:

- **Groups with source elements but no matching elements:** use `groupingBy(classifier, filtering(predicate, downstream))`. The group is kept with an empty List or an aggregate value of 0.
- **Groups completely absent from the source that must still be displayed:** you need the full group catalog from the business domain, then fill in any missing keys.

For example, the department catalog may be an enum, a configuration table, or catalog data in a database. Iterate over this catalog to build the complete Map:

~~~java
Map<Department, List<Employee>> completeReport =
        new EnumMap<>(Department.class);

for (Department department : Department.values()) {
    completeReport.put(
            department,
            grouped.getOrDefault(department, List.of())
    );
}
~~~

Do not assume `groupingBy` automatically creates keys for every enum, department, or product category. The collector only groups elements that are actually passed to it.

Nor should you rely on the mutability of the Map returned by `groupingBy`: the API contract does not guarantee the Map type, mutability, serializability, or thread-safety. Creating a dedicated result Map makes the group catalog and data ownership explicit.

## 7. Common Mistakes

**Filtering before `groupingBy`:** groups with no remaining elements will have no key. Move the predicate into downstream `filtering` when you need to preserve groups that appeared in the source.

**Assuming `filtering` creates all groups:** groups with no source elements are still absent. Supplement groups from the business catalog if the report needs to be complete.

**Confusing an empty List with a missing key:** use `containsKey` to check key presence. `get(key)` can return `null` when a key is absent, whereas a group with an empty result normally returns an empty List.

**Using a downstream collector with the wrong type:** the predicate receives the element type being grouped. If the downstream collector needs a different type, use `mapping` to transform the type before collecting.

**Assuming the Map is ordered or mutable:** `groupingBy` does not guarantee a concrete Map type. Choose an overload with a `mapFactory` or construct your own Map if deterministic type and order are required.

## 8. Application Checklist

- Determine whether the report must retain groups that appeared in the source even with no matching results.
- Place `Collectors.filtering(predicate, downstream)` inside `groupingBy`.
- Choose the appropriate downstream collector: `toList()`, `counting()`, `mapping(...)`, `toSet()`.
- Distinguish groups present in the source without results from groups completely absent.
- Use a business group catalog to fill in absent groups if the report requires them.
- Do not rely on Map type or key ordering that `groupingBy` does not guarantee.

`Collectors.filtering` has been a current API since Java 9. It is the right tool for filtering within each group when you need to retain groups that appeared in the source even when the downstream result is empty.