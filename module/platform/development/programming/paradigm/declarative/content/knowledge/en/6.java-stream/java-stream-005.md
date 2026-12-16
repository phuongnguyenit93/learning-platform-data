# Grouping, Partitioning, and Composing Collectors

Java Streams allow describing how a stream of elements is transformed into a result. When the result needs to be organized into groups, split into two sides, or aggregate multiple metrics simultaneously, we commonly use collectors from the Collectors class.

Three important operations are:

- **Grouping:** gathers elements sharing the same classification key into a group.
- **Partitioning:** splits elements into two groups based on a true/false predicate.
- **Composing collectors (downstream/composed collectors):** places one collector inside another so each group is counted, summed, mapped, filtered, reduced to an extremum, or transformed into another result.

For example, from a list of employees, we can create a map of employee counts by department, separate active and inactive employees, or compute average salary per department. These requirements describe the shape of the result to be received; the Stream runtime and collector coordinate data accumulation.

## 1. Mental Model: Source, Pipeline, and Collector

A pipeline typically has a data source, intermediate transformations, and a terminal operation. When the terminal operation is collect, the collector defines how elements are gathered into the result.

~~~mermaid
flowchart LR
    A["Data source"] --> B["Stream pipeline"]
    B --> C["Collector"]
    C --> D["Result: Map, List, Set, or aggregate value"]
    C --> E["Classify elements"]
    E --> F["Downstream collector"]
    F --> D
~~~

The running examples use an employee data type:

~~~java
import java.util.List;

record Employee(
    String name,
    String department,
    String level,
    double salary,
    boolean active,
    List<String> skills
) {}
~~~

The examples use record for conciseness, compatible with Java 16 and later. For Java 8 through Java 15, replace record with a regular class and use getters such as getName(), getDepartment(), or getSalary(). List.of is from Java 9; List.copyOf is from Java 10; filtering and flatMapping are from Java 9; teeing is from Java 12. If using Java 8, replace List.of with Arrays.asList, omit collectors not yet available in that version, and use a regular class instead of record.

An illustrative list:

~~~java
List<Employee> employees = List.of(
    new Employee("An", "Engineering", "Senior", 4200, true,
        List.of("Java", "SQL")),
    new Employee("Bình", "Engineering", "Junior", 2600, true,
        List.of("Java")),
    new Employee("Chi", "Sales", "Senior", 3900, true,
        List.of("Negotiation", "CRM")),
    new Employee("Dũng", "Sales", "Junior", 2400, false,
        List.of("CRM")),
    new Employee("Hà", "People", "Senior", 3600, true,
        List.of("Recruiting", "Coaching"))
);
~~~

Basic collectors reside in java.util.stream.Collectors. Static imports can be used to keep example code concise:

~~~java
import java.util.Map;
import java.util.Set;
import java.util.Optional;
import java.util.DoubleSummaryStatistics;
import static java.util.stream.Collectors.*;
~~~

## 2. Grouping with groupingBy

groupingBy takes a classification function (classifier). This function generates a group key for each element. By default, the result is a Map where each key maps to a list of elements sharing that key.

~~~java
Map<String, List<Employee>> byDepartment =
    employees.stream()
        .collect(groupingBy(Employee::department));
~~~

The result has the form:

~~~text
Engineering -> [An, Bình]
Sales       -> [Chi, Dũng]
People      -> [Hà]
~~~

Reading the expression part by part:

1. employees.stream() creates a stream from the list.
2. Employee::department extracts the department as the classification key.
3. groupingBy groups employees sharing the same department.
4. The default inner collector is toList(), so each group becomes a List.

### 2.1. Grouping by an Expression

A group key does not have to be a simple field. It can be normalized or computed from the element:

~~~java
Map<String, List<Employee>> bySalaryBand =
    employees.stream()
        .collect(groupingBy(
            e -> e.salary() >= 4000 ? "HIGH" : "STANDARD"
        ));
~~~

The classifier should produce stable keys with clear business meaning. If multiple source values are grouped under the same key, ensure the classification rule reflects the requirement accurately.

### 2.2. Multi-Level Grouping

groupingBy calls can be nested to create multi-level groups, such as department and then level:

~~~java
Map<String, Map<String, List<Employee>>> byDepartmentAndLevel =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            groupingBy(Employee::level)
        ));
~~~

Result shape:

~~~text
Engineering
  Senior -> [An]
  Junior -> [Bình]
Sales
  Senior -> [Chi]
  Junior -> [Dũng]
People
  Senior -> [Hà]
~~~

Each outer groupingBy collector creates department groups; the inner collector further classifies elements within each group by level. Multiple levels can be nested, though deeply nested Maps become hard to read and use. If consumers frequently need that structure, consider creating a dedicated result type or summary record.

### 2.3. Choosing the Result Map Type

By default, groupingBy does not guarantee a specific Map implementation, key iteration order, or Map mutability. When a specific Map type is required, use the overload with a mapFactory:

~~~java
Map<String, List<Employee>> sortedDepartments =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            java.util.TreeMap::new,
            toList()
        ));
~~~

TreeMap sorts keys in natural order. You can pass another supplier such as LinkedHashMap::new if you need to preserve the insertion order of keys generated from an ordered stream. Element ordering inside each group also depends on the downstream collector and source properties.

Three commonly used overloads:

| Call | Meaning |
|---|---|
| groupingBy(classifier) | Groups into Map<K, List<T>> |
| groupingBy(classifier, downstream) | Groups and uses another collector to aggregate each group |
| groupingBy(classifier, mapFactory, downstream) | Selects the Map type and downstream collector for each group |

If the classifier returns null, the JDK's standard groupingBy throws NullPointerException. Normalize missing values into an explicit key, such as "UNKNOWN", or filter them out per business rules before grouping.

## 3. Partitioning with partitioningBy

partitioningBy splits elements into exactly two groups based on a Predicate:

- true: elements satisfying the condition.
- false: elements not satisfying the condition.

~~~java
Map<Boolean, List<Employee>> byActive =
    employees.stream()
        .collect(partitioningBy(Employee::active));
~~~

The result has two Boolean keys, true and false. Unlike groupingBy over an arbitrary key, partitioningBy always represents both sides, even when one side has no elements.

You can read the data more clearly by extracting the two groups:

~~~java
List<Employee> activeEmployees = byActive.get(true);
List<Employee> inactiveEmployees = byActive.get(false);
~~~

### 3.1. Partitioning with a Downstream Collector

The second overload allows aggregating each side:

~~~java
Map<Boolean, Long> countByActive =
    employees.stream()
        .collect(partitioningBy(
            Employee::active,
            counting()
        ));
~~~

The result is the counts of active and inactive employees. You can also sum salaries across both sides:

~~~java
Map<Boolean, Double> salaryByActive =
    employees.stream()
        .collect(partitioningBy(
            Employee::active,
            summingDouble(Employee::salary)
        ));
~~~

### 3.2. Choosing groupingBy or partitioningBy?

If splitting by a single Boolean condition, partitioningBy expresses the intent directly. If classifying into multiple groups, groupingBy is more suitable.

| Need | Suitable Collector |
|---|---|
| Split active and inactive employees | partitioningBy(Employee::active) |
| Split by department | groupingBy(Employee::department) |
| Split by computed salary band | groupingBy(classifier) |
| Split true/false and count each side | partitioningBy(predicate, counting()) |
| Group by department and compute average | groupingBy(classifier, averagingDouble(...)) |

You could use groupingBy with a Boolean-returning classifier, but partitioningBy makes clear that there are only two groups and guarantees both keys are present.

## 4. Downstream Collectors: Aggregating Inside Each Group

A downstream collector is the collector passed into groupingBy or partitioningBy. The outer collector defines the groups; the inner collector defines the result accumulated for each group.

~~~java
Map<String, Long> employeeCount =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            counting()
        ));
~~~

Result:

~~~text
Engineering -> 2
Sales       -> 2
People      -> 1
~~~

Replacing the default toList() with counting() changes the Map's value type from List<Employee> to Long.

### 4.1. Counting, Summing, Averaging, and Statistics

Commonly used downstream collectors:

~~~java
Map<String, Long> countByDepartment =
    employees.stream()
        .collect(groupingBy(Employee::department, counting()));

Map<String, Double> totalSalaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            summingDouble(Employee::salary)
        ));

Map<String, Double> averageSalaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            averagingDouble(Employee::salary)
        ));

Map<String, DoubleSummaryStatistics> salaryStatsByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            summarizingDouble(Employee::salary)
        ));
~~~

DoubleSummaryStatistics provides count, sum, min, max, and average. This is convenient when multiple metrics on the same attribute are needed without iterating over the list multiple times.

### 4.2. Transforming Elements Within Each Group with mapping

If only employee names are needed instead of full Employee objects:

~~~java
Map<String, List<String>> namesByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            mapping(Employee::name, toList())
        ));
~~~

mapping takes a mapper and a downstream collector. Each element in the group is transformed into a new value before the inner collector accumulates it.

toSet() can be used to collect unique names:

~~~java
Map<String, java.util.Set<String>> uniqueNamesByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            mapping(Employee::name, toSet())
        ));
~~~

toSet() does not guarantee iteration order. If order matters, choose a collector or data structure with explicit ordering guarantees.

### 4.3. Filtering Inside Groups with filtering

There are two ways to place a filter, and they can produce different Maps.

**Filtering before grouping:**

~~~java
Map<String, List<Employee>> activeByDepartment =
    employees.stream()
        .filter(Employee::active)
        .collect(groupingBy(Employee::department));
~~~

A department with only inactive employees will not appear in the Map.

**Filtering in the downstream collector:**

~~~java
Map<String, List<Employee>> activeByDepartmentWithEmptyGroups =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            filtering(Employee::active, toList())
        ));
~~~

In the second approach, a department created by the classifier can still appear with an empty list if none of its employees pass the downstream predicate. The filtering collector was added in Java 9.

Choose filter placement based on result semantics: if you want to drop groups with no matching elements entirely, filter before grouping; if you want to keep observed groups and represent post-filter empty groups, use filtering downstream.

### 4.4. Flattening Nested Data with flatMapping

Each employee can have multiple skills. To obtain the set of skills per department:

~~~java
Map<String, java.util.Set<String>> skillsByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            flatMapping(
                e -> e.skills().stream(),
                toSet()
            )
        ));
~~~

flatMapping turns each employee into a Stream of skills, then flattens the sub-streams so the downstream collector receives individual skills. The flatMapping collector was added in Java 9.

Using mapping(Employee::skills, toList()) would yield a list of skill lists. flatMapping is appropriate when you want to gather elements inside sub-collections into the same group.

### 4.5. Selecting the Maximum or Minimum Element

Collectors provides maxBy and minBy, which take a Comparator and return an Optional of the selected element:

~~~java
Map<String, java.util.Optional<Employee>> highestPaidByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            maxBy(java.util.Comparator.comparingDouble(Employee::salary))
        ));
~~~

Each group is formed from at least one element, so the Optional in the result normally holds a value. The Optional type is preserved in the collector signature to accurately represent potential absence when used standalone.

If you want to obtain Employee directly and rely on the invariant that every group has at least one element:

~~~java
Map<String, Employee> highestPaidByDepartmentDirect =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            collectingAndThen(
                maxBy(java.util.Comparator.comparingDouble(Employee::salary)),
                optional -> optional.orElseThrow(
                    () -> new IllegalStateException("Empty group")
                )
            )
        ));
~~~

collectingAndThen applies a finishing function to the result of the downstream collector. Use this when non-emptiness is guaranteed by the grouping mechanism and a simpler result type is desired.

### 4.6. Joining Strings with joining

To create a string of employee names within each department:

~~~java
Map<String, String> namesJoinedByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            mapping(
                Employee::name,
                joining(", ")
            )
        ));
~~~

joining can accept a delimiter, prefix, and suffix. It is suitable for display strings or labels; do not use joined strings as a data interchange format if values may contain the delimiter without an escaping rule.

## 5. Combining Multiple Aggregations with teeing

Sometimes a group needs two independent aggregations whose results are then combined. teeing takes two downstream collectors and a merger function. It sends the same input elements to both collectors and then merges the two results.

For example, calculating average salary from sum and count:

~~~java
Map<String, Double> averageSalaryUsingTeeing =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            teeing(
                summingDouble(Employee::salary),
                counting(),
                (sum, count) -> count == 0 ? 0.0 : sum / count
            )
        ));
~~~

Within each group:

1. summingDouble computes total salary.
2. counting counts employees.
3. The merger function divides total by count.

For this example, averagingDouble is shorter and should be preferred if only the average is needed. teeing is useful when coordinating two distinct results without writing a complex custom accumulator. teeing was added in Java 12.

You can construct a dedicated statistics result:

~~~java
record SalaryRange(double minimum, double maximum) {}

Map<String, SalaryRange> salaryRangeByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            teeing(
                minBy(java.util.Comparator.comparingDouble(Employee::salary)),
                maxBy(java.util.Comparator.comparingDouble(Employee::salary)),
                (min, max) -> new SalaryRange(
                    min.orElseThrow().salary(),
                    max.orElseThrow().salary()
                )
            )
        ));
~~~

This example assumes every group has at least one employee, which holds for groups created by groupingBy from source elements. If the input data is empty, the resulting Map is empty and the merger function is not called for any group.

## 6. reducing and collectingAndThen

### 6.1. reducing

reducing allows combining elements within a group into a single value using a reduction operation. For instance, total salary can be expressed with reducing:

~~~java
Map<String, Double> salaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            reducing(
                0.0,
                Employee::salary,
                Double::sum
            )
        ));
~~~

However, for common aggregations, summingDouble, counting, averagingDouble, or summarizingDouble are usually easier to read and express intent more clearly.

A reduction operation used with parallel streams must be associative. For example, arithmetic addition is mathematically associative, though floating-point numbers can exhibit rounding discrepancies when summation order changes. Do not write reduction operations that depend on order or external state.

### 6.2. collectingAndThen

collectingAndThen takes a collector and applies a finishing function to its result:

~~~java
Map<String, List<Employee>> immutableGroups =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            collectingAndThen(toList(), List::copyOf)
        ));
~~~

The group lists are copied into unmodifiable lists. The outer Map can still be mutable; if an immutable Map is also needed, wrap or convert the Map after collecting.

collectingAndThen is useful for normalizing final results, converting types, creating DTOs, or encapsulating data. The finisher function should be pure and must not mutate external state.

## 7. Grouping into a Map of Values Instead of Lists

groupingBy defaults to producing Map<K, List<T>>. Downstream collectors allow replacing the List with an aggregated value:

| Goal | Collector |
|---|---|
| List of elements | groupingBy(key) |
| Count per group | groupingBy(key, counting()) |
| Sum of an attribute | groupingBy(key, summingDouble(...)) |
| Average of an attribute | groupingBy(key, averagingDouble(...)) |
| Summary statistics | groupingBy(key, summarizingDouble(...)) |
| Set of unique values | groupingBy(key, mapping(mapper, toSet())) |
| Maximum value | groupingBy(key, maxBy(comparator)) |
| Joined string | groupingBy(key, mapping(mapper, joining(...))) |

Example, count of active employees per department:

~~~java
Map<String, Long> activeCountByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            filtering(Employee::active, counting())
        ));
~~~

On Java 8, the downstream filtering collector is not yet available. You can filter before groupingBy, keeping in mind that departments with no remaining elements after filtering will disappear from the result. If all departments must be retained even with a count of 0, pre-initialize the key list or use another aggregation strategy.

## 8. Distinguishing groupingBy, toMap, and reduce

These three approaches can produce a Map or an aggregated value, but their intents differ.

### 8.1. groupingBy: One Key Has Multiple Elements

~~~java
Map<String, List<Employee>> employeesByDepartment =
    employees.stream()
        .collect(groupingBy(Employee::department));
~~~

This is the natural choice when each key can correspond to multiple elements and we want to keep or aggregate all elements in the group.

### 8.2. toMap: Mapping Each Element to a Key-Value Pair

~~~java
Map<String, Employee> employeeByName =
    employees.stream()
        .collect(toMap(Employee::name, e -> e));
~~~

toMap throws IllegalStateException by default if two elements produce the same key. When keys may collide, provide a merge function:

~~~java
Map<String, Employee> highestPaidByName =
    employees.stream()
        .collect(toMap(
            Employee::name,
            e -> e,
            (left, right) -> left.salary() >= right.salary() ? left : right
        ));
~~~

The merge function must resolve conflicts according to business rules. If the stream can execute in parallel, the merge operation should be associative and must not depend on external state. Do not arbitrarily pick the first or last element if duplicate-key records carry important business meaning.

### 8.3. toMap with an Aggregation Function

If only total salary by department is needed, you can use:

~~~java
Map<String, Double> salaryTotals =
    employees.stream()
        .collect(toMap(
            Employee::department,
            Employee::salary,
            Double::sum
        ));
~~~

The result is equivalent in intent to groupingBy combined with summingDouble. groupingBy typically expresses the "group then aggregate" model more clearly, while toMap is useful when you want direct control over how duplicate-key values are merged.

### 8.4. reduce: Collapsing the Entire Stream into One Result

reduce is appropriate when the result is a single value formed by an associative combination operation without needing a mutable accumulation container. For example:

~~~java
double totalSalary =
    employees.stream()
        .mapToDouble(Employee::salary)
        .sum();
~~~

For numeric aggregations, specialized terminal operations such as sum, average, or summaryStatistics are usually easier to understand. collect is more appropriate when the result needs to be a Map, List, Set, or a container mutated during accumulation.

Do not use reduce to mutate a shared ArrayList or Map. Using a mutable identity and an accumulator with side effects inside reduce can fail, especially when the stream executes in parallel. Use a collector designed for mutable reduction.

## 9. How a Collector Works

A Collector describes how elements are accumulated into a result. Conceptually, it has four main components:

| Component | Role |
|---|---|
| supplier | Creates a new accumulation container |
| accumulator | Adds an element to a container |
| combiner | Combines two independently accumulated containers |
| finisher | Transforms the accumulation container into the final result |

For a collector accumulating into a List, a common implementation works like this:

1. supplier creates a new List container, often an ArrayList.
2. accumulator appends each element to the list.
3. combiner merges lists across parallel processing branches.
4. finisher returns the result list or is skipped if the collector has the identity-finish characteristic. The contract of Collectors.toList() does not guarantee the concrete class, mutability, or thread safety of the returned List.

Collectors such as groupingBy follow this same model, where the container is a Map holding sub-group containers.

### 9.1. Characteristics

A Collector can declare several characteristics:

- **IDENTITY_FINISH:** the accumulation container is already the final result type, requiring no finisher conversion.
- **UNORDERED:** the collector does not promise to preserve the source's encounter order.
- **CONCURRENT:** the accumulator may be called concurrently on the same accumulation container per the collector's contract.

Do not attach these characteristics unless the collector genuinely satisfies the contract. For instance, a collector using ArrayList can depend on ordering and is not safe when multiple threads mutate a single container simultaneously.

### 9.2. Why Combiners Matter

In a parallel stream, the runtime may split the source into multiple partitions. Each partition is accumulated into its own container, and then the combiner merges those containers. If the combiner is not equivalent to sequential processing, the result can be wrong.

The merge operation must be consistent with the accumulator and identity. For numeric aggregations, prefer standard collectors over writing custom collectors unless there is a specific requirement.

## 10. Parallelism and Grouping

parallelStream() can be used with collectors:

~~~java
Map<String, Long> counts =
    employees.parallelStream()
        .collect(groupingBy(Employee::department, counting()));
~~~

That does not automatically make the query faster. Regular groupingBy may create thread-local Maps and merge them, and the merge cost can be significant with many groups or small datasets.

### 10.1. groupingByConcurrent

When encounter order does not need to be preserved, consider groupingByConcurrent:

~~~java
Map<String, Long> concurrentCounts =
    employees.parallelStream()
        .collect(groupingByConcurrent(
            Employee::department,
            counting()
        ));
~~~

This collector uses a concurrent Map and carries concurrent and unordered characteristics. It can reduce the cost of merging intermediate Maps in certain workloads. The result guarantees neither key order nor element order. Do not assume inner collections in the result are thread-safe for concurrent modification after collection completes.

### 10.2. When Should You Run in Parallel?

Parallelism can be beneficial when:

- The data source is large enough to offset splitting and merging overhead.
- Per-element work is relatively expensive.
- Processing functions have no side effects and can run independently.
- The aggregation combines accurately across data partitions.
- The system has suitable CPU resources and is not contended by other workloads.

Parallelism is usually unsuitable when the source is small, work is too light, the output requires a specific order, or lambdas access shared state. Measure on data representative of real workloads.

## 11. Common Pitfalls When Grouping and Aggregating

### 11.1. Using Unstable Grouping Keys

If a classifier returns values that change over time or depend on external state, the same element can fall into different groups across runs. Group keys should be computed from element data and clear business rules.

### 11.2. Dropping Empty Groups

Filtering before grouping removes keys that have no remaining elements. If a report requires every department even when it has zero active employees, use downstream filtering or initialize the result from a complete department catalog and populate metrics afterward.

### 11.3. Assuming an Ordered Map

Do not rely on the iteration order of the Map returned by default groupingBy. If ordering is a requirement, choose an appropriate mapFactory or sort the result after collecting.

### 11.4. Forgetting Duplicate Keys in toMap

toMap without a merge function throws an error if multiple elements yield the same key. Decide explicitly how to handle them: reject duplicate data, select a record by criteria, or aggregate the values.

### 11.5. Using the Wrong Collector for the Goal

If you need total employee count, use counting instead of building a List and calling size. If you only need names, use mapping to avoid retaining whole objects. If you need a unique skill set, use flatMapping combined with toSet.

### 11.6. Side Effects in Mappers or Accumulators

Do not mutate external variables, write to a shared Map, or call services from lambdas just to accumulate results. Side effects make pipelines hard to predict, hard to test, and prone to bugs when switched to parallel streams.

### 11.7. Failing to Determine the Exact Result Type

Downstream collectors change the Map's value type. For example:

~~~java
Map<String, List<Employee>> a = ...;
Map<String, Long> b = ...;
Map<String, Double> c = ...;
Map<String, java.util.Set<String>> d = ...;
~~~

Determine the desired output type first, and then choose the corresponding downstream collector.

## 12. Comprehensive Example: Department HR Report

Requirement: for each department, determine employee count, active employee count, total salary, average salary, highest-paid employee, and skill set.

You can define a result record:

~~~java
record SalarySummary(double total, long employeeCount) {}

Map<String, SalarySummary> salarySummaryByDepartment =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            teeing(
                summingDouble(Employee::salary),
                counting(),
                SalarySummary::new
            )
        ));
~~~

Here teeing coordinates two collectors with clear result types: one returning total salary, the other returning employee count. The merger creates SalarySummary from both results. For this example, averagingDouble is still shorter if only the average is needed; teeing is suitable when retaining multiple metrics simultaneously.

A simpler, easier-to-verify approach is building separate reports per metric:

~~~java
Map<String, Long> employeeCount =
    employees.stream()
        .collect(groupingBy(Employee::department, counting()));

Map<String, Long> activeCount =
    employees.stream()
        .filter(Employee::active)
        .collect(groupingBy(Employee::department, counting()));

Map<String, Double> averageSalary =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            averagingDouble(Employee::salary)
        ));

Map<String, java.util.Optional<Employee>> highestPaid =
    employees.stream()
        .collect(groupingBy(
            Employee::department,
            maxBy(java.util.Comparator.comparingDouble(Employee::salary))
        ));
~~~

Separate Maps for activeCount, highestPaid, and skillsByDepartment can be added using filtering, maxBy, and flatMapping as shown in the earlier examples. This approach traverses the source multiple times. For small in-memory lists, clarity can outweigh eliminating one traversal pass. For large datasets or single-pass sources, design a strongly typed custom collector or accumulator to gather multiple statistics in one pass. Measure performance before optimizing.

## 13. Decision Guide for Choosing Collectors

When facing an aggregation requirement, follow this sequence:

1. **Need to split into groups by key?** If yes, start with groupingBy.
2. **Only splitting by true/false?** Use partitioningBy.
3. **Does each group keep elements or an aggregated value?** Use the default toList or pick a downstream collector.
4. **Need to transform element types before accumulating?** Use mapping.
5. **Need to filter or flatten data inside groups?** Consider filtering or flatMapping.
6. **Need multiple independent aggregations?** Consider teeing or a typed custom accumulator.
7. **Keys can collide but only one value is needed?** Use toMap with a clearly defined merge function.
8. **Specific ordering or Map type required?** Choose a mapFactory or sort the result.
9. **Need parallel execution?** Verify associativity, side effects, data size, and benchmark performance.

## 14. Testing Grouping and Partitioning Results

Collector tests should focus on classification rules, element completeness, and aggregation logic:

| Case | What to Verify |
|---|---|
| Empty stream | groupingBy returns an empty Map; partitioningBy has two empty Boolean groups |
| Single group | All elements are gathered under the right key |
| Multiple groups | No element lands in the wrong group |
| Null classification key | Behavior is handled explicitly before groupingBy |
| Predicate always true or false | partitioningBy still has both keys, one group may be empty |
| Empty group after filtering | Distinguish pre-filtering from downstream filtering |
| Duplicate keys in toMap | Merge function is applied properly or duplicate data is rejected |
| Multiple equal elements | Distinguish List keeping duplicates from Set removing duplicates |
| Parallel stream | Logically equivalent result, no dependence on shared state |

With a small dataset, calculate expected results by hand and compare Maps by keys and values. If the collector produces an unordered Set or Map, compare contents rather than relying on iteration order.

For monetary totals or exact measurements, consider BigDecimal and rounding rules instead of double. The examples above use double to focus on collector structure, not as guidance for storing currency.

## 15. Self-Check Exercises

### Exercise 1: Grouping by Department

From the Employee list, build a Map from department to list of employee names. Then build a Map from department to employee count. Compare the result types of the two Maps.

### Exercise 2: Partitioning by Status

Use partitioningBy to separate active and inactive employees. Also produce a count of elements on each side. Test with a list containing no inactive employees.

### Exercise 3: Multi-Level Grouping

Build a Map from department to a Map from level to employee count. Explain which collector creates the outer layer and which creates the inner layer.

### Exercise 4: Unique Skills

Use groupingBy and flatMapping to create a unique set of skills per department. Test with an employee sharing skills with another employee.

### Exercise 5: Distinguishing filtering

Compare filtering active employees before groupingBy with using filtering inside groupingBy. Create a department with only inactive employees and observe that key in both results.

### Exercise 6: Handling Duplicate Keys

Build a Map from department code to a single Employee using toMap. When multiple employees belong to the same department, define a merge function selecting the highest-paid employee. Then compare with groupingBy and maxBy.

### Exercise 7: Combining Multiple Metrics

Use teeing to compute sum and count, then combine them into an average. Compare with averagingDouble and explain when teeing provides clearer expression.

## 16. Summary Notes

groupingBy classifies elements by key; partitioningBy splits elements by a Boolean condition; downstream collectors define how elements within each group are aggregated. Collectors such as counting, summingDouble, mapping, filtering, flatMapping, maxBy, collectingAndThen, and teeing enable composing multiple steps while keeping the pipeline declarative.

When choosing a collector, start from the result shape and the meaning of each group. Clarify classification keys, empty-group handling, duplicates, ordering, null handling, and parallel safety. A good pipeline both yields correct results and communicates aggregation intent so readers can verify and maintain it.
