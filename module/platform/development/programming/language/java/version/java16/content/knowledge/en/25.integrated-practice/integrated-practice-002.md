# Creating Grouped Reports by Record Key Using Streams and Method References

A summary report often needs to group records by multiple attributes, compute counts and averages, and sort the results for display. Java 16 can solve this problem cleanly using **records**, the **Stream API**, **Collectors.groupingBy**, **Collectors.teeing**, and **method references**.

In this practice, we build a student score report grouped by two keys: department and level. A `GroupKey` record represents the grouping key; `groupingBy` groups students by that key; downstream collectors compute statistics and collect names; and finally a stream converts the map into an ordered list of reports.

These techniques remain applicable in modern Java. Records were finalized in Java 16, `Stream.toList()` was introduced in Java 16, and `Collectors.teeing()` has been available since Java 12. This lesson uses Java 16 syntax and does not rely on preview or deprecated APIs.

## 1. Objectives and Input Data

Suppose a training application has a list of students. Each student has an ID, name, department, level, and score. The report needs to display:

- Department and level.
- Number of students in each group.
- Average score.
- Highest score.
- List of student names.

Sample data:

| ID | Student | Department | Level | Score |
|---|---|---|---|---:|
| S01 | An | Engineering | Junior | 86 |
| S02 | Bình | Engineering | Junior | 91 |
| S03 | Chi | Engineering | Senior | 95 |
| S04 | Hà | Engineering | Senior | 89 |
| S05 | Dũng | Sales | Junior | 78 |
| S06 | Giang | Sales | Junior | 82 |

We want the result to contain three groups:

- Engineering / Junior: 2 students, average 88.5, highest 91.
- Engineering / Senior: 2 students, average 92.0, highest 95.
- Sales / Junior: 2 students, average 80.0, highest 82.

If we group by department alone, Junior and Senior would be merged together. Therefore, the grouping key needs to contain both `department` and `level`.

## 2. Using a Record as the Grouping Key

Records are well-suited for data types primarily used as value carriers. Java automatically generates the constructor, accessors, `equals()`, `hashCode()`, and `toString()` based on the record's components.

Declaring the grouping key:

```java
record GroupKey(String department, String level) {}
```

Two `GroupKey` objects with the same `department` and `level` will be equal by value:

```java
var first = new GroupKey("Engineering", "Junior");
var second = new GroupKey("Engineering", "Junior");

System.out.println(first.equals(second)); // true
```

This property makes records natural keys for `Map`. `Collectors.groupingBy()` uses the result of the classifier function as the map key; students with the same record key are placed into the same group.

Grouping keys should be immutable. `String` is immutable, so the record above does not hold a mutable object that could change `equals()` or `hashCode()` results after being placed into a map.

If a record component is a collection or mutable object, consider defensive copying and ensure the data used as a key does not change while stored in the map.

## 3. Declaring Records for Students and Results

We use a record for the input data:

```java
record Student(
        String id,
        String name,
        String department,
        String level,
        int score
) {
    GroupKey groupKey() {
        return new GroupKey(department, level);
    }
}
```

The `groupKey()` method creates a grouping key from the two components. When passing `Student::groupKey` to `groupingBy`, the stream calls this method for each student.

Record holding a group's statistics:

```java
record GroupMetrics(
        long count,
        double average,
        int highestScore,
        List<String> names
) {
    GroupMetrics {
        names = List.copyOf(names);
    }
}
```

`List.copyOf()` creates a copy that cannot be modified through the returned list. This prevents `GroupMetrics` from exposing a mutable list created by the collector.

Report record pairing the grouping key with its metrics:

```java
record GroupReport(GroupKey key, GroupMetrics metrics) {}
```

Separating `GroupKey`, `GroupMetrics`, and `GroupReport` clarifies three responsibilities: identifying the group, holding computed metrics, and representing the final result. In a larger application, these records can be placed as top-level types in separate files.

## 4. Grouping with Collectors.groupingBy

`groupingBy()` accepts a classifier function. This function takes an input element and returns the grouping key.

Simple example:

```java
Map<GroupKey, List<Student>> groups =
        students.stream()
                .collect(Collectors.groupingBy(Student::groupKey));
```

For each `Student`, the method reference `Student::groupKey` is equivalent to the lambda:

```java
student -> student.groupKey()
```

The result is a `Map<GroupKey, List<Student>>`. Each key is a `GroupKey` value, and each value is the list of students belonging to that group.

This approach is easy to understand, but if you only need statistics, keeping the entire intermediate list may be unnecessary. You can pass a downstream collector to aggregate each group directly during collection.

## 5. Combining Multiple Aggregations with Collectors.teeing

`Collectors.teeing()` combines two downstream collectors on the same stream of elements. After both collectors finish, a merger function receives both results and produces the final result.

We need two branches:

1. `summarizingInt(Student::score)` computes count, sum, average, min, and max of scores.
2. `mapping(Student::name, toList())` extracts student names and collects them into a list.

Combining them:

```java
var metricsCollector = Collectors.teeing(
        Collectors.summarizingInt(Student::score),
        Collectors.mapping(Student::name, Collectors.toList()),
        (statistics, names) -> new GroupMetrics(
                statistics.getCount(),
                statistics.getAverage(),
                statistics.getMax(),
                names
        )
);
```

`teeing()` takes three arguments:

- First collector: computes `IntSummaryStatistics`.
- Second collector: collects the list of names.
- Merger: combines both results into `GroupMetrics`.

The method references `Student::score` and `Student::name` point to the accessors generated automatically by the record. They are concise when an existing method matches the functional interface expected by the collector.

The merger still uses a lambda because it needs to combine two independent results (`statistics` and `names`) into a new object.

## 6. Completing the Collection by Record Key

We pass the newly created downstream collector into the overload of `groupingBy`:

```java
Map<GroupKey, GroupMetrics> metricsByGroup =
        students.stream()
                .collect(Collectors.groupingBy(
                        Student::groupKey,
                        metricsCollector
                ));
```

The entire aggregation can be written inline:

```java
Map<GroupKey, GroupMetrics> metricsByGroup =
        students.stream()
                .collect(Collectors.groupingBy(
                        Student::groupKey,
                        Collectors.teeing(
                                Collectors.summarizingInt(Student::score),
                                Collectors.mapping(
                                        Student::name,
                                        Collectors.toList()
                                ),
                                (statistics, names) -> new GroupMetrics(
                                        statistics.getCount(),
                                        statistics.getAverage(),
                                        statistics.getMax(),
                                        names
                                )
                        )
                ));
```

Conceptual result:

```text
Engineering / Junior
  count = 2
  average = 88.5
  highest = 91
  names = [An, Bình]

Engineering / Senior
  count = 2
  average = 92.0
  highest = 95
  names = [Chi, Hà]

Sales / Junior
  count = 2
  average = 80.0
  highest = 82
  names = [Dũng, Giang]
```

Note: the downstream collector only receives the elements of a single group, not the key that `groupingBy` is using. Therefore, the resulting map has `GroupKey` keys and `GroupMetrics` values; the next step pairs them into `GroupReport`.

## 7. Converting the Map into a Report List

By default, `groupingBy()` creates a map whose iteration order is not guaranteed. If the report needs a stable order, sort explicitly before outputting.

```java
List<GroupReport> reports =
        metricsByGroup.entrySet()
                .stream()
                .map(entry -> new GroupReport(
                        entry.getKey(),
                        entry.getValue()
                ))
                .sorted(Comparator.comparing(
                        GroupReport::key,
                        Comparator.comparing(GroupKey::department)
                                .thenComparing(GroupKey::level)
                ))
                .toList();
```

Step-by-step explanation:

- `entrySet().stream()` creates a stream from the key/value pairs.
- `map()` converts each entry into a `GroupReport`.
- `GroupReport::key` extracts the grouping key from the report.
- `GroupKey::department` and `GroupKey::level` define the sort order by department, then by level.
- `toList()` collects the results into a list.

`Stream.toList()` was added in Java 16 and returns an unmodifiable list. If the next step needs to add or remove elements, you can use:

```java
List<GroupReport> mutableReports =
        reports.stream()
                .collect(Collectors.toCollection(ArrayList::new));
```

Do not rely on the current iteration order of `HashMap` to present reports. Explicit sorting makes results easy to test and consistent across runs.

## 8. Using Method References to Format and Output the Report

We write a method that takes a `GroupReport` and returns a formatted line of text:

```java
static String format(GroupReport report) {
    GroupKey key = report.key();
    GroupMetrics metrics = report.metrics();

    return String.format(
            Locale.ROOT,
            "%-14s | %-10s | %5d | %8.1f | %4d | %s",
            key.department(),
            key.level(),
            metrics.count(),
            metrics.average(),
            metrics.highestScore(),
            String.join(", ", metrics.names())
    );
}
```

Then use method references for transformation and output:

```java
reports.stream()
        .map(GroupedReport::format)
        .forEach(System.out::println);
```

The two method references serve different roles:

- `GroupedReport::format` is a reference to a static method taking a `GroupReport`.
- `System.out::println` is a reference to the instance method `println` on the `System.out` object.

They correspond to:

```java
reports.stream()
        .map(report -> GroupedReport.format(report))
        .forEach(line -> System.out.println(line));
```

Method references do not always make code easier to read. Use them when an existing method directly expresses the needed operation; if multi-step transformations or conditional logic are required, a lambda is often clearer.

## 9. Complete Program Running on Java 16

Create `GroupedReport.java`:

```java
package vn.example.report;

import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Comparator;
import java.util.stream.Collectors;

public class GroupedReport {

    public static void main(String[] args) {
        List<Student> students = List.of(
                new Student("S01", "An", "Engineering", "Junior", 86),
                new Student("S02", "Bình", "Engineering", "Junior", 91),
                new Student("S03", "Chi", "Engineering", "Senior", 95),
                new Student("S04", "Hà", "Engineering", "Senior", 89),
                new Student("S05", "Dũng", "Sales", "Junior", 78),
                new Student("S06", "Giang", "Sales", "Junior", 82)
        );

        List<GroupReport> reports = buildReport(students);

        System.out.println(
                "Department     | Level      | Count | Average | High | Students"
        );
        System.out.println(
                "-------------------------------------------------------------------"
        );

        reports.stream()
                .map(GroupedReport::format)
                .forEach(System.out::println);
    }

    static List<GroupReport> buildReport(List<Student> students) {
        Objects.requireNonNull(students, "students");

        Map<GroupKey, GroupMetrics> metricsByGroup =
                students.stream()
                        .collect(Collectors.groupingBy(
                                Student::groupKey,
                                Collectors.teeing(
                                        Collectors.summarizingInt(Student::score),
                                        Collectors.mapping(
                                                Student::name,
                                                Collectors.toList()
                                        ),
                                        (statistics, names) -> new GroupMetrics(
                                                statistics.getCount(),
                                                statistics.getAverage(),
                                                statistics.getMax(),
                                                names
                                        )
                                )
                        ));

        return metricsByGroup.entrySet()
                .stream()
                .map(entry -> new GroupReport(
                        entry.getKey(),
                        entry.getValue()
                ))
                .sorted(Comparator.comparing(
                        GroupReport::key,
                        Comparator.comparing(GroupKey::department)
                                .thenComparing(GroupKey::level)
                ))
                .toList();
    }

    static String format(GroupReport report) {
        GroupKey key = report.key();
        GroupMetrics metrics = report.metrics();

        return String.format(
                Locale.ROOT,
                "%-14s | %-10s | %5d | %8.1f | %4d | %s",
                key.department(),
                key.level(),
                metrics.count(),
                metrics.average(),
                metrics.highestScore(),
                String.join(", ", metrics.names())
        );
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field);
        String normalized = value.trim();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }

        return normalized;
    }

    private record Student(
            String id,
            String name,
            String department,
            String level,
            int score
    ) {
        Student {
            id = requireText(id, "id");
            name = requireText(name, "name");
            department = requireText(department, "department");
            level = requireText(level, "level");

            if (score < 0 || score > 100) {
                throw new IllegalArgumentException(
                        "score must be between 0 and 100"
                );
            }
        }

        GroupKey groupKey() {
            return new GroupKey(department, level);
        }
    }

    private record GroupKey(String department, String level) {
        GroupKey {
            department = requireText(department, "department");
            level = requireText(level, "level");
        }
    }

    private record GroupMetrics(
            long count,
            double average,
            int highestScore,
            List<String> names
    ) {
        GroupMetrics {
            names = List.copyOf(names);
        }
    }

    private record GroupReport(
            GroupKey key,
            GroupMetrics metrics
    ) {
        GroupReport {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(metrics, "metrics");
        }
    }
}
```

In this example:

- Records model the input data, grouping key, and result.
- `groupingBy()` forms groups by multiple components of the record key.
- `teeing()` combines score statistics and the list of names in a single collection pass.
- Method references express accessors and formatting operations.
- `toList()` creates an unmodifiable result list.
- Record compact constructors validate input data and copy the result list.

## 10. Compiling and Running

Directory structure:

```text
project/
  src/
    vn/
      example/
        report/
          GroupedReport.java
  out/
```

Check the JDK:

```bash
java -version
javac -version
```

Compile with the Java 16 language/API target:

```bash
javac --release 16 -d out src/vn/example/report/GroupedReport.java
```

Run the program:

```bash
java -cp out vn.example.report.GroupedReport
```

Expected output:

```text
Department     | Level      | Count | Average | High | Students
-------------------------------------------------------------------
Engineering    | Junior     |     2 |     88.5 |   91 | An, Bình
Engineering    | Senior     |     2 |     92.0 |   95 | Chi, Hà
Sales          | Junior     |     2 |     80.0 |   82 | Dũng, Giang
```

If compiling with a newer JDK, `--release 16` verifies that the code only uses APIs present in Java 16. When deploying on a newer JDK, compile against the release target supported by the project.

## 11. Why Are Record Keys Suitable for groupingBy?

A grouping key should have stable equality and hash code behavior. Records automatically generate `equals()` and `hashCode()` based on their components, so two keys with equal values are treated as the same group.

Example:

```java
var a = new GroupKey("Engineering", "Junior");
var b = new GroupKey("Engineering", "Junior");

Map<GroupKey, Integer> counts = new java.util.HashMap<>();
counts.put(a, 2);
counts.merge(b, 1, Integer::sum);

System.out.println(counts.get(a)); // 3
```

If you use a regular class and forget to override `equals()` and `hashCode()`, different instances may not be recognized as the same key despite having identical attributes. Records avoid this common mistake when modeling value-based keys.

However, a record only generates component-based equality. If a component holds a mutable object, mutating that object can affect the key's stability. For map keys, use immutable components such as `String`, enums, or other immutable records.

## 12. Choosing the Right Collector for Report Requirements

Not every report needs `teeing()`. Choose collectors based on the data actually needed.

| Requirement | Suitable Collector |
|---|---|
| Group elements into a list by key | `groupingBy(classifier)` |
| Count elements per group | `counting()` |
| Compute average of integers | `averagingInt()` |
| Compute sum and min/max/average/count statistics | `summarizingInt()` |
| Transform elements before collecting | `mapping()` |
| Combine two downstream results | `teeing()` |
| Create a map ordered by key | `groupingBy(classifier, mapFactory, downstream)` |

If you only need the student count and average score, a simpler collector can be used:

```java
Map<GroupKey, Double> averageByGroup =
        students.stream()
                .collect(Collectors.groupingBy(
                        Student::groupKey,
                        Collectors.averagingInt(Student::score)
                ));
```

If you need both statistics and a list of names, `teeing()` lets you combine two downstream collectors without iterating over each group's student list again in application code.

## 13. Handling Missing Data, Empty Groups, and Ordering

`groupingBy()` only creates keys for groups that have elements in the stream. If a report needs to display groups with zero students and a count of 0, you must have a list of expected groups and fill in the missing ones after collection.

Example:

```java
List<GroupKey> expectedGroups = List.of(
        new GroupKey("Engineering", "Junior"),
        new GroupKey("Engineering", "Senior"),
        new GroupKey("Sales", "Junior"),
        new GroupKey("Support", "Intern")
);
```

You can then build the complete report from `expectedGroups`, looking up the collected metrics and supplying default metrics for groups that did not appear.

For invalid input data, establish a consistent policy:

- Reject records missing keys such as department or level.
- Decide whether null/missing scores are skipped or must fail with an error.
- Do not treat a score of 0 as missing data if 0 is a valid value.
- Normalize letter case and whitespace before building the key if business rules require it.

The record in this lesson validates required fields and restricts scores from 0 to 100. Real-world rules should be adjusted to fit the business domain.

## 14. Is Using a Parallel Stream Appropriate?

You can replace `students.stream()` with `students.parallelStream()`, but do not assume parallel execution is automatically faster.

`groupingBy()` in a parallel stream may create intermediate maps and then merge them. Merge overhead, group sizes, core count, and element count all affect performance. If the dataset is small, sequential processing is simpler and often faster.

Consider a parallel stream when:

- The dataset is sufficiently large.
- Per-element computation has significant cost.
- The collector can safely combine results.
- You have benchmarked with realistic load and an environment close to production.

`groupingByConcurrent()` is another option when concurrent reduction is needed and result ordering is not required. However, it is not automatically faster in all cases. Consider stream source characteristics, contention across keys, and ordering requirements.

Do not mutate a shared collection from inside `map()` or `forEach()` in a parallel stream. Let the collector manage result accumulation.

## 15. Common Pitfalls

**Using separate loose fields as keys.** If grouping by both department and level, creating `GroupKey` ensures value-based equality and hash codes are handled consistently.

**Using a record with mutable components as a key.** Mutating a component after inserting the key into a map can break lookups. Prefer immutable components.

**Assuming the downstream collector receives the grouping key.** The collector in `groupingBy(classifier, downstream)` only receives the group's elements. To pair the key into the report, transform `entrySet()` after collecting.

**Assuming a map is always ordered.** Default maps do not guarantee display order. Sort entries or reports before outputting.

**Iterating over a list multiple times to compute individual metrics.** When multiple results are needed, `summarizingInt()` and `teeing()` can combine aggregations into a single collector.

**Confusing `Stream.toList()` with a mutable list.** `toList()` returns an unmodifiable list. If a mutable list is required, choose a collector that creates a specific collection.

**Using method references for every lambda.** If multi-step processing or conditionals are needed, a lambda can be easier to read.

**Assuming `parallelStream()` always speeds things up.** The cost of splitting and combining data can outweigh parallel gains, especially on small datasets.

**Not validating data before grouping.** Null keys, empty strings, or unnormalized data can create wrong groups or cause collection to fail. Validate inputs according to business rules.

## 16. Key Takeaways

- Records are well-suited for representing value-based grouping keys.
- `equals()` and `hashCode()` are generated based on record components.
- `Student::groupKey` serves as the classifier method reference for `groupingBy()`.
- `Collectors.groupingBy()` groups elements by key.
- `Collectors.teeing()` combines two downstream collectors into one result.
- `summarizingInt()` provides count, sum, average, min, and max.
- `mapping()` transforms elements before the downstream collector receives them.
- `Map.entrySet().stream()` converts a map into a sortable report stream.
- `Comparator.comparing()` and method references express multi-component ordering.
- `Stream.toList()` was introduced in Java 16 and returns an unmodifiable list.
- Parallel streams require benchmarking; they are not the default choice for every report.
- `Collectors.teeing()` has existed since Java 12 and remains usable in Java 16 and modern JDKs.

This practice combines records, Streams, and method references to produce reports grouped by multiple attributes. Records provide stable value keys; collectors handle grouping and aggregation; method references clarify access and transformation operations. This structure can be extended to revenue reports by region, order counts by status, or employee statistics by department and level.

## References

- [JEP 395 – Records](https://openjdk.org/jeps/395) — records finalized in Java 16.
- [Java Language Specification, Java SE 16 – Records](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html#jls-8.10) — record declarations and record class semantics.
- [Stream API – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html) — Stream operations and `Stream.toList()`.
- [Collectors – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Collectors.html) — `groupingBy`, `teeing`, `mapping`, and statistical collectors.
- [Method References – The Java Tutorials](https://docs.oracle.com/javase/tutorial/java/javaOO/methodreferences.html) — syntax and kinds of method references.
