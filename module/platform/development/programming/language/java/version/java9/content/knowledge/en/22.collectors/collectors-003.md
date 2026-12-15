# Collectors.flatMapping and Flattening Each Element's Data

## Objectives

When each input element contains a sub-collection, we often need to gather all child elements into a single result or group them by some category. For example, each employee has multiple skills, each order has multiple items, or each department has multiple employees and each employee has multiple certifications.

Java 9 introduced **Collectors.flatMapping** to solve this case directly inside a Collector. It takes an input element, transforms it into a Stream of zero, one, or more child elements, and passes those child elements into a downstream Collector.

Its most useful feature is that you can combine flatMapping with groupingBy or partitioningBy to flatten data individually within each group, instead of manually building intermediate structures.

## 1. What Is Collectors.flatMapping?

Collectors.flatMapping is a factory method in the java.util.stream.Collectors class. This method creates an intermediate Collector responsible for:

1. Receiving an element of type T from the source Stream.
2. Using the mapper to transform that element into a Stream containing elements of type U.
3. Taking each element U from the inner Stream in turn and passing it to the downstream Collector.
4. Repeating the process for subsequent input elements.

The word "flat" reflects flattening multiple inner Streams into a single sequence of values collected by the downstream collector.

General signature:

~~~java
public static <T, U, A, R> Collector<T, ?, R> flatMapping(
        Function<? super T, ? extends Stream<? extends U>> mapper,
        Collector<? super U, A, R> downstream)
~~~

Where:

- T: type of elements in the source Stream.
- U: type of each element produced from the inner Stream.
- mapper: function converting an element T into a Stream of elements U.
- downstream: Collector receiving each element U to accumulate the result.
- R: final result type produced by the downstream collector.

An element T can produce:

- An empty Stream: contributes no elements.
- A Stream with one element: contributes exactly one value.
- A Stream with multiple elements: contributes all of those values.

Thus, flatMapping represents a one-to-many or one-to-zero relationship between source data and target data.

## 2. Distinguishing Stream.flatMap and Collectors.flatMapping

Both APIs share the same flattening idea, but they operate in two different positions.

### Stream.flatMap

flatMap is an intermediate operation on a Stream. It turns each source element into an inner Stream and produces a single flattened Stream for subsequent operations to process:

~~~java
List<String> allSkills = employees.stream()
        .flatMap(employee -> employee.skills().stream())
        .collect(Collectors.toList());
~~~

After flatMap, the Stream contains only skills. The employee's group information is no longer automatically preserved in the result.

### Collectors.flatMapping

flatMapping is a downstream Collector. It flattens child values directly during the accumulation process of another Collector:

~~~java
Map<String, Set<String>> skillsByDepartment =
        employees.stream().collect(
                Collectors.groupingBy(
                        Employee::department,
                        Collectors.flatMapping(
                                employee -> employee.skills().stream(),
                                Collectors.toSet()
                        )
                )
        );
~~~

Here groupingBy still groups by department. flatMapping only flattens the skill lists of the employees belonging to each department, and then the downstream collector gathers the skills into the corresponding Set.

| Criterion | Stream.flatMap | Collectors.flatMapping |
|---|---|---|
| API type | Intermediate Stream operation | Factory method creating a Collector |
| Usage position | In the pipeline before the terminal operation | Inside collect or a downstream collector |
| Direct result | A flattened Stream | The result produced by the downstream Collector |
| Use with groupingBy | Possible, but requires keeping the key in an intermediate element | Flattens directly inside each group |
| Typical purpose | Turns a nested Stream into a single Stream | Gathers child elements within a Collector structure |

If you just need a flat Stream for further processing, use Stream.flatMap. If you need to flatten data inside an aggregation such as groupingBy, use Collectors.flatMapping.

## 3. Using flatMapping with groupingBy

This is the most common case: a source element has multiple child elements, and the result needs to be grouped by an attribute of the source element.

Suppose each employee has a name, a department, and a list of skills:

~~~java
record Employee(
        String name,
        String department,
        List<String> skills
) {
}
~~~

The goal is to create a Map where:

- The key is the department name.
- The value is the set of skills of all employees in that department.
- Duplicate skills appear only once.

Collector structure:

~~~java
Map<String, Set<String>> skillsByDepartment =
        employees.stream().collect(
                Collectors.groupingBy(
                        Employee::department,
                        Collectors.flatMapping(
                                employee -> employee.skills().stream(),
                                Collectors.toSet()
                        )
                )
        );
~~~

You can read the structure from the inside out:

1. employee -> employee.skills().stream() creates the Stream of skills for one employee.
2. Collectors.flatMapping flattens the skill Streams of employees in the same group.
3. Collectors.toSet() collects skills into a Set.
4. Collectors.groupingBy groups employees by department and applies the downstream Collector to each group.

Each group gets its own downstream Collector. Therefore, skills from one department are not mixed with another department.

### Groups Still Exist When There Are No Child Elements

Suppose the Support department has one employee, but their skill list is empty. That employee is still passed into groupingBy, so the Support group is still created. flatMapping receives an empty Stream, and the downstream collector creates an empty collection.

This is an important point compared to filtering employees before groupingBy. If you drop employees with empty skill lists before grouping, a department that only has such employees could disappear from the result.

## 4. Choosing an Appropriate Downstream Collector

flatMapping does not decide how the result is stored. It only forwards child elements to the downstream collector. The downstream Collector decides how they are accumulated.

| Downstream | Result | Behavior |
|---|---|---|
| Collectors.toList() | List | Keeps collected elements, including duplicate values |
| Collectors.toSet() | Set | Removes duplicate values according to equals/hashCode |
| Collectors.toCollection(TreeSet::new) | TreeSet | Removes duplicates and sorts in natural order |
| Collectors.counting() | Long | Counts child elements |
| Collectors.summingInt(mapper) | Integer | Applies the mapper directly to each element U to produce an int and sums them; no extra Collectors.mapping needed |
| Collectors.mapping(...) | Downstream result | Transforms each child element before accumulating |

Example collecting a list of skills while keeping duplicates:

~~~java
List<String> allSkills = employees.stream().collect(
        Collectors.flatMapping(
                employee -> employee.skills().stream(),
                Collectors.toList()
        )
);
~~~

Example collecting unique skills in sorted order:

~~~java
Set<String> sortedSkills = employees.stream().collect(
        Collectors.flatMapping(
                employee -> employee.skills().stream(),
                Collectors.toCollection(TreeSet::new)
        )
);
~~~

If you need to count the total number of skills, you can use downstream counting:

~~~java
long skillCount = employees.stream().collect(
        Collectors.flatMapping(
                employee -> employee.skills().stream(),
                Collectors.counting()
        )
);
~~~

The result of flatMapping depends on the downstream collector. Choose the downstream collector according to requirements for ordering, duplicates, data types, and aggregation.

## 5. Combining with Other Collectors

flatMapping can be nested with other downstream Collectors to build multi-level aggregations.

### Combining with partitioningBy

partitioningBy splits data into two groups based on a boolean condition. Each group can use flatMapping to flatten child values:

~~~java
Map<Boolean, Set<String>> skillsByActive =
        employees.stream().collect(
                Collectors.partitioningBy(
                        Employee::active,
                        Collectors.flatMapping(
                                employee -> employee.skills().stream(),
                                Collectors.toSet()
                        )
                )
        );
~~~

This example assumes Employee has an active() method returning a boolean. The result has two keys, true and false; each value is the set of skills of the corresponding employees.

### Combining with filtering

You can filter each child element before passing it to the downstream collector:

~~~java
Map<String, Set<String>> nonBlankSkillsByDepartment =
        employees.stream().collect(
                Collectors.groupingBy(
                        Employee::department,
                        Collectors.flatMapping(
                                employee -> employee.skills().stream(),
                                Collectors.filtering(
                                        skill -> !skill.isBlank(),
                                        Collectors.toSet()
                                )
                        )
                )
        );
~~~

Here filtering filters the skills after flatMapping has flattened them. This lets you remove empty or whitespace-only strings while preserving the group structure.

### Combining with mapping

mapping transforms each element without changing the number of elements. You can use mapping as the downstream collector of flatMapping when you need to transform child elements before storing them:

~~~java
Collectors.flatMapping(
        employee -> employee.skills().stream(),
        Collectors.mapping(
                String::toUpperCase,
                Collectors.toSet()
        )
)
~~~

For each employee, skills are flattened, converted to uppercase, and collected into a Set.

## 6. Handling Empty Streams, Nulls, and Resource Closing

### Empty Streams

If the mapper returns Stream.empty(), that source element contributes no values to the downstream collector:

~~~java
Collectors.flatMapping(
        employee -> employee.skills().isEmpty()
                ? Stream.empty()
                : employee.skills().stream(),
        Collectors.toSet()
)
~~~

The group's entry is still created if the source element entered groupingBy; only the downstream value collection is empty if all inner Streams are empty.

### Mapper Returning null

By API contract, if the mapper returns null instead of a Stream, flatMapping treats it as an empty Stream. However, in application code, you should return Stream.empty() to clearly express intent and avoid using null as a control value.

Note that if employee.skills() is null, the expression employee.skills().stream() will throw a NullPointerException before the mapper returns a Stream. If the data may contain null lists, handle it directly inside the mapper:

~~~java
employee -> employee.skills() == null
        ? Stream.empty()
        : employee.skills().stream()
~~~

### Inner Streams Are Closed Automatically

Each Stream created by the mapper is closed after its elements have been passed to the downstream collector. Therefore, if the inner Stream has a close handler, that handler runs after processing that inner Stream finishes.

You should not reuse the same inner Stream for multiple source elements. A Stream can only be consumed once; create a new Stream in the mapper for each element.

## 7. Parallel Streams and Correctness

flatMapping can be used in parallel pipelines:

~~~java
Map<String, Set<String>> skillsByDepartment =
        employees.parallelStream().collect(
                Collectors.groupingBy(
                        Employee::department,
                        Collectors.flatMapping(
                                employee -> employee.skills().stream(),
                                Collectors.toSet()
                        )
                )
        );
~~~

The downstream Collector processes the child elements produced from each source element. When using a parallel Stream, accumulation may happen across multiple branches and then be combined according to the Collector's mechanism.

To preserve correctness:

- The mapper should be side-effect-free and must not mutate the source data.
- Do not use a shared mutable Collection to manually add elements from the mapper.
- Choose a downstream Collector whose behavior matches the requirements.
- Do not assume element ordering if the downstream collector or source does not guarantee order.
- Only use parallel when the workload is large enough to offset the cost of splitting work and combining results.

Collectors.toSet() makes no guarantee on iteration order. If you need sorted order, use TreeSet. If you need to preserve encounter order in a List, choose downstream toList() and ensure the source Stream is ordered.

## 8. Complete Runnable Example

File FlatMappingCollectorDemo.java:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class FlatMappingCollectorDemo {
    record Employee(
            String name,
            String department,
            List<String> skills
    ) {
    }

    public static void main(String[] args) {
        List<Employee> employees = List.of(
                new Employee("An", "Data", List.of("SQL", "Python")),
                new Employee("Binh", "Platform",
                        List.of("Java", "Kubernetes")),
                new Employee("Chi", "Data", List.of("Python", "SQL")),
                new Employee("Dung", "Support", List.of())
        );

        Map<String, TreeSet<String>> skillsByDepartment =
                employees.stream().collect(
                        Collectors.groupingBy(
                                Employee::department,
                                Collectors.flatMapping(
                                        employee -> employee.skills().stream(),
                                        Collectors.toCollection(TreeSet::new)
                                )
                        )
                );

        System.out.println("Data: " + skillsByDepartment.get("Data"));
        System.out.println("Platform: "
                + skillsByDepartment.get("Platform"));
        System.out.println("Support size: "
                + skillsByDepartment.get("Support").size());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 FlatMappingCollectorDemo.java
java FlatMappingCollectorDemo
~~~

Expected output:

~~~text
Data: [Python, SQL]
Platform: [Java, Kubernetes]
Support size: 0
~~~

Output explanation:

- The two Data employees have SQL and Python skills. TreeSet merges duplicate values and sorts them.
- The Platform group contains Java and Kubernetes.
- The Support group still exists because of employee Dung, but the skill list is empty so the downstream collector produces an empty TreeSet.
- TreeSet ensures the printed output has a deterministic order, making output verification convenient.

## 9. Common Mistakes

| Mistake | Cause | How to Fix |
|---|---|---|
| Using flatMapping as a direct operation on Stream | Confused with Stream.flatMap | Call Collectors.flatMapping inside collect or a downstream Collector |
| Passing a mapper that returns a Collection | Mapper requires a Stream | Use collection.stream() or Stream.of(...) |
| Forgetting the downstream Collector | flatMapping needs to know how to accumulate child elements | Pass toList(), toSet(), counting(), or an appropriate Collector |
| Using toSet() while expecting deterministic order | Set does not guarantee encounter order | Use TreeSet if sorting is needed, or List if preserving order is needed |
| Assuming groups without child elements disappear | Confused with filtering before groupingBy | flatMapping produces an empty result for downstream; the group still exists if it has source elements |
| Returning an already-used inner Stream | Streams cannot be consumed twice | Create a fresh Stream in the mapper for each source element |
| Calling stream() on a null Collection | NullPointerException occurs before mapper returns | Check for null and return Stream.empty() |
| Adding elements to a shared Collection in mapper | Side effects and race condition risk | Let the downstream Collector manage accumulation |

## 10. Usage Checklist

- Identify the source element type T and the child element type U.
- The mapper must return a Stream of child elements.
- Choose the downstream Collector based on requirements for List, Set, ordering, counting, or aggregation.
- Use flatMapping inside groupingBy or partitioningBy when you need to flatten per group.
- Explicitly handle empty or null child lists.
- Never reuse a consumed inner Stream.
- Do not mutate shared state inside the mapper.
- Verify ordering, duplicates, and empty groups with an example that has deterministic output.
- Remember that Collectors.flatMapping was added in Java 9 and remains a current API.

Collectors.flatMapping lets you combine one-to-many relationships with Collector accumulation mechanisms. When nested inside groupingBy or partitioningBy, a program can flatten child data per group directly, clearly, and in a testable way.