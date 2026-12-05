# Streamable for Combining, Filtering, and Transforming Result Sets

In the **Streams and Wrappers** chapter of the **SPRING_DATA_COMMONS** module, `Streamable<T>` is a convenient abstraction for working with multiple elements returned by a repository. It extends `Iterable<T>` usage with operations for concatenating results, filtering elements, and transforming types.

This lesson focuses on combining results already obtained in the application, understanding the exact timing of processing, and building a service that returns an employee directory list. Repository examples must be placed inside an application configured with the Spring Data module for a specific data store.

## 1. Where Does Streamable Sit in the Processing Flow?

`Streamable<T>` belongs to the `org.springframework.data.util` package, extending both `Iterable<T>` and `Supplier<Stream<T>>`. You can iterate over it with `for-each` or obtain a Java stream to apply additional operations. See the [Streamable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/util/Streamable.html).

Distinguish three layers in a search request:

| Layer | Example | Responsibility |
| --- | --- | --- |
| Store query | Find employees by department | Select data at the source |
| Result wrapper | `Streamable<Employee>` | Provide iteration and element composition |
| Java processing logic | `filter(Employee::isActive)` | Filter or transform the application objects being iterated |

Minimal example with in-memory data:

```java
import java.util.List;
import org.springframework.data.util.Streamable;

Streamable<Integer> numbers = Streamable.of(List.of(1, 2, 3, 4));

Streamable<String> labels = numbers
        .filter(number -> number % 2 == 0)
        .map(number -> "N-" + number);

List<String> result = labels.toList();
// ["N-2", "N-4"]
```

Reading the chain in order: the source has four numbers; keep even numbers; map each number to a label; finally build a list. The source variables retain their original meaning, because `filter` and `map` return a new `Streamable`.

Commonly used methods:

| Method | Purpose |
| --- | --- |
| `Streamable.of(iterable)` | Wrap an iterable source |
| `Streamable.empty()` | Create a source with no elements |
| `and(other)` | Concatenate elements from another source |
| `filter(predicate)` | Keep elements matching the condition |
| `map(mapper)` | Transform each element into a new value |
| `flatMap(mapper)` | Flatten nested streams into a single sequence of elements |
| `stream()` | Obtain a Java stream to perform additional operations |
| `toList()` | Collect results into an unmodifiable list |

The table above describes wrapper utilities, not a list of operations that will be translated into database queries.

## 2. Declaring Repositories Returning Streamable

Spring Data allows using `Streamable` as the return type for multi-result query methods. How queries are generated and which return types are actually supported still depends on the store module. See [Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html).

Suppose the domain type `Employee` is mapped and provides the following properties and getters:

| Property | Type | Getter |
| --- | --- | --- |
| `id` | `Long` | `getId()` |
| `fullName` | `String` | `getFullName()` |
| `department` | `String` | `getDepartment()` |
| `active` | `boolean` | `isActive()` |

Every employee in the example has a non-null identifier. Illustrative repository:

```java
import org.springframework.data.repository.Repository;
import org.springframework.data.util.Streamable;

public interface EmployeeRepository extends Repository<Employee, Long> {

    Streamable<Employee> findByDepartmentOrderByIdAsc(String department);

    Streamable<Employee> findByFullNameContainingIgnoreCaseOrderByIdAsc(
            String text);
}
```

Here, the department and name conditions belong to derived queries. Operations subsequently called on the result belong to Java-side processing. The mechanism for returning `Streamable` and concatenating results is described in [Using Streamable as Query Method Return Type](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.collections-and-iterables.streamable).

To observe the behavior clearly, use this small dataset:

| id | fullName | department | active |
| ---: | --- | --- | --- |
| 10 | An | DEV | true |
| 20 | Binh | OPS | true |
| 30 | Chi | DEV | false |
| 40 | Dang | SALES | true |

With a case-insensitive substring match on name:

- Searching department `DEV` returns IDs `[10, 30]`.
- Searching name containing `an` returns IDs `[10, 40]`.
- Employee ID 10 appears in both results.

This is hypothetical data to explain the algorithm. When applying this in practice, use string-matching operators supported by your store and project version.

## 3. and Concatenates Results, Preserving Duplicates

Combining two results:

```java
Streamable<Employee> byDepartment =
        repository.findByDepartmentOrderByIdAsc("DEV");

Streamable<Employee> byName =
        repository.findByFullNameContainingIgnoreCaseOrderByIdAsc("an");

Streamable<Employee> combined = byDepartment.and(byName);
```

With the data above, the order of IDs after concatenation is:

```text
byDepartment: [10, 30]
byName:       [10, 40]
combined:     [10, 30, 10, 40]
```

`and` performs concatenation: it traverses the first source and then the second source. It does not automatically deduplicate or globally re-sort. You can inspect the concatenation implementation in [Spring Data Commons Streamable source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/util/Streamable.java).

This leads to three distinct design decisions:

1. **Keep duplicates?** For an employee suggestion list, you usually want only one entry per employee ID.
2. **Which source takes priority?** If the same ID has differing data, the application needs a clear selection rule.
3. **How is the output sorted?** Two individually ID-sorted sources do not form a globally ID-sorted result.

In the example, `[10, 30, 10, 40]` is not globally ascending. If the output must be sorted by name, add a dedicated sorting step after selecting which employees appear.

### Two Repository Calls Remain Two Calls

The following concise expression does not turn into a single store query with an `OR` condition:

```java
Streamable<Employee> combined =
        repository.findByDepartmentOrderByIdAsc("DEV")
                .and(repository
                        .findByFullNameContainingIgnoreCaseOrderByIdAsc("an"));
```

Java must evaluate the repository method calls to obtain the receiver and argument before calling `and`. The wrapper has no information to merge those two operations back into one new query.

If the actual requirement is a single search condition at the source, design a query method, Query by Example, or repository fragment appropriate for the store. Choose service-level concatenation when the business requirement calls for combining two separate result sources.

## 4. filter and map: Filtering Objects, Changing Representation

Continuing with `combined` above:

```java
Streamable<Employee> activeEmployees =
        combined.filter(Employee::isActive);

Streamable<String> employeeNames =
        activeEmployees.map(Employee::getFullName);

List<String> names = employeeNames.toList();
// ["An", "An", "Dang"]
```

Employee ID 30 is excluded because they are inactive. Both occurrences of ID 10 remain; `filter` only applies a predicate, and `map` only transforms values. Neither step adds uniqueness by ID.

### Mapping to a DTO Is Not a Store-Level Projection

Define a DTO using a Java record, requiring Java 17 or later for examples using records:

```java
public record EmployeeCard(
        Long id,
        String fullName,
        String department) {

    public static EmployeeCard from(Employee employee) {
        return new EmployeeCard(
                employee.getId(),
                employee.getFullName(),
                employee.getDepartment());
    }
}
```

Transform in the application:

```java
Streamable<EmployeeCard> cards = activeEmployees.map(EmployeeCard::from);
```

This operation creates `EmployeeCard` instances from the `Employee` objects being iterated. It does not instruct the store to read only those three columns. If the goal is reducing retrieved data, design a projection directly in the query contract according to the store's capabilities.

Similarly, `filter(Employee::isActive)` does not add `active = true` to the declared query. If fetching only active employees is a common requirement and the source is large, consider moving that condition into the query.

### Use flatMap When One Element Produces Multiple Values

Standalone example with two department groups:

```java
Streamable<List<String>> groups = Streamable.of(
        List.of("DEV", "OPS"),
        List.of("DEV", "SALES"));

Streamable<String> departments = groups.flatMap(List::stream);

List<String> result = departments.stream()
        .distinct()
        .sorted()
        .toList();
// ["DEV", "OPS", "SALES"]
```

`map` fits when each element turns into a single output value; `flatMap` fits when each element turns into a sub-stream to be flattened. In this example, `distinct` and `sorted` are Java `Stream` operations called after `stream()`.

## 5. Deduplicating by the Proper Business Identifier

Java's `Stream.distinct()` relies on the element's `equals` method. Therefore, calling `distinct()` directly on entities requires appropriate `equals`/`hashCode` definitions. See [Java Stream — distinct](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html#distinct()).

For the employee list, the requirement is uniqueness by `id`. A clear option is collecting into a `LinkedHashMap<Long, Employee>`, using the employee ID as key and keeping the first-seen object.

```java
Map<Long, Employee> uniqueById = combined
        .filter(Employee::isActive)
        .stream()
        .collect(Collectors.toMap(
                Employee::getId,
                Function.identity(),
                (first, later) -> first,
                LinkedHashMap::new));
```

`Collectors.toMap` lets you specify key extraction, value extraction, duplicate key resolution, and target map type. See the [Collectors API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html).

In this case:

- The key is `id`, so two objects with the same ID are merged even if they are not the same reference.
- The merge function `(first, later) -> first` keeps the first-seen object.
- `LinkedHashMap` preserves key insertion order.
- After filtering and merging, the remaining ID order is `[10, 40]`.

The rule of keeping the first record fits the example's preference for the department source. It does not prove the first record holds newer data. If the two queries read at different points in time, the application must decide whether that discrepancy is acceptable or whether a stronger consistency requirement is needed.

Do not deduplicate by name when the goal is uniqueness per employee. Two people can share the same name; conversely, one employee ID could appear with two different spellings across data from different sources.

## 6. Complete Service for the Employee Directory

The following service uses `EmployeeRepository` and `EmployeeCard` introduced above. It executes a single workflow: fetch both groups, keep active employees, merge by ID, and return DTOs.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.data.util.Streamable;

public final class EmployeeDirectoryService {

    private final EmployeeRepository repository;

    public EmployeeDirectoryService(EmployeeRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public List<EmployeeCard> search(
            String department,
            String namePart) {

        Objects.requireNonNull(department, "department");
        Objects.requireNonNull(namePart, "namePart");

        Streamable<Employee> byDepartment =
                repository.findByDepartmentOrderByIdAsc(department);

        Streamable<Employee> byName =
                repository.findByFullNameContainingIgnoreCaseOrderByIdAsc(
                        namePart);

        Map<Long, Employee> uniqueById = byDepartment
                .and(byName)
                .filter(Employee::isActive)
                .stream()
                .collect(Collectors.toMap(
                        Employee::getId,
                        Function.identity(),
                        (first, later) -> first,
                        LinkedHashMap::new));

        return Streamable.of(uniqueById.values())
                .map(EmployeeCard::from)
                .toList();
    }
}
```

With the call `search("DEV", "an")`, the progression on the hypothetical data is:

| Step | Employee ID sequence |
| --- | --- |
| Department result | `[10, 30]` |
| Name result | `[10, 40]` |
| Concatenated with `and` | `[10, 30, 10, 40]` |
| Filtered for active employees | `[10, 10, 40]` |
| Merged by ID, keeping first | `[10, 40]` |
| Mapped to DTOs | Two `EmployeeCard`s for An and Dang |

Filtering before merging is a business choice. If an old inactive record appeared before an active record with the same ID, the workflow above drops the inactive one first and then selects the retained record. Swapping the two steps can yield a different result. Establish a consistent rule when data from different sources is not uniform.

If the final order must be by name then ID, add a sorting step after creating the list:

```java
List<EmployeeCard> sorted = cards.stream()
        .sorted(Comparator
                .comparing(EmployeeCard::fullName)
                .thenComparing(EmployeeCard::id))
        .toList();
```

In this added snippet, `cards` is the list returned by the service; `java.util.Comparator` must be imported. The example assumes both name and ID are non-null. Final output sorting is an independent decision from priority ordering during deduplication.

## 7. Understanding Laziness and Re-Iterability Properly

`Streamable`'s `map` and `filter` operations build wrappers around stream-supplying functions. Transformations are applied during iteration, not pre-stored as a result list merely by declaring the chain. This implementation is shown in the [Streamable source code](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/util/Streamable.java).

However, deferring transformations in Java does not mean the repository query has not run. For typical repository results, `Streamable` is a convenience wrapper over the full result; by itself, it does not guarantee incremental database reading or reduced memory consumption. See the [Consuming Large Query Results table](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-methods).

### Each Traversal Needs a Valid Source

Example using a stable list:

```java
List<Integer> source = List.of(1, 2, 3);

Streamable<Integer> transformed = Streamable.of(source)
        .map(number -> number * 10);

List<Integer> firstPass = transformed.toList();
List<Integer> secondPass = transformed.toList();

// Both lists contain [10, 20, 30].
```

The two calls traverse the source and apply the transformation twice. It is not an automatic caching mechanism for `map` results. Therefore, keep predicates and mappers purely computing values—do not send notifications, write data, or perform actions that the application only wants executed once.

For sources backed by `Supplier<Stream<T>>`, each traversal must be given a usable stream. The implementation obtains a stream from the supplier when requested; see the [LazyStreamable source code](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/util/LazyStreamable.java).

Appropriate approach for an in-memory list:

```java
Streamable<Integer> repeatable = Streamable.of(source::stream);

List<Integer> firstPass = repeatable.toList();
List<Integer> secondPass = repeatable.toList();
```

Pattern to avoid:

```java
Stream<Integer> once = source.stream();

// The supplier always returns the exact same once-created stream.
Streamable<Integer> broken = Streamable.of(() -> once);

List<Integer> firstPass = broken.toList();
List<Integer> secondPass = broken.toList(); // Reuses an already-consumed stream.
```

A Java stream can only be used once; reusing it can throw `IllegalStateException`. See [Stream usage rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html). Snippets using `Stream` require importing `java.util.stream.Stream`.

### Wrapping a Collection Does Not Take a Snapshot

```java
List<Integer> mutableSource = new ArrayList<>(List.of(1, 2));

Streamable<Integer> view = Streamable.of(mutableSource);

mutableSource.add(3);

List<Integer> result = view.toList();
// [1, 2, 3]
```

The source remains the list passed in. In this example, the mutation occurred before traversal, so the new element is visible on the subsequent pass. Do not mutate a collection while iterating over it.

If you need to freeze the set of elements when creating the wrapper, copy it first:

```java
Streamable<Integer> snapshot =
        Streamable.of(List.copyOf(mutableSource));
```

This is a copy of element references. If the elements are mutable entities, copying the list does not make the entities immutable. The snippets above require importing `java.util.ArrayList`.

### Materialize Results When Computed Output Must Be Reused

When a pipeline is expensive and the same output is used multiple times, collect it into a list at an appropriate boundary:

```java
List<EmployeeCard> computed = employees
        .filter(Employee::isActive)
        .map(EmployeeCard::from)
        .toList();

Streamable<EmployeeCard> reusable = Streamable.of(computed);
```

In this snippet, `employees` is an existing `Streamable<Employee>`. Traversing `reusable` uses the already-created DTOs without re-running the filtering and mapping above.

`Streamable.toList()` and `toSet()` return unmodifiable collections. If you need a list where elements can be added or removed, construct `new ArrayList<>(computed)`. This does not alter the mutability of the objects inside the list.

## 8. Streamable, Stream, and Store Resources

Choose return types according to data-reading needs, not solely by whether a name contains the word "stream":

| Type | Matching need |
| --- | --- |
| `List<T>` | Need an explicit result collection to return or index |
| `Streamable<T>` | Need a convenient API to iterate, concatenate, filter, and transform result sets |
| `Stream<T>` from query | Need streaming using the mechanism supported by the store |
| `Slice<T>` or `Window<T>` | Need controlled chunked fetching within supported bounds |

A query returning `Stream<T>` may be tied to store resources and must be closed per its usage contract. Do not wrap a resource-backed stream into `Streamable.of(() -> stream)` and treat its lifecycle as solved. Guidance on closing result streams is in [Streaming Query Results](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-streaming).

`Streamable` also does not carry built-in guarantees of a reactive pipeline. The service example above does not implement backpressure, automatic next-page fetching, or cursor-based traversal of massive datasets.

In JPA applications, accessing lazy associations inside a mapper still depends on the application's persistence context. Creating a wrapper does not ensure associations are loaded or accessible outside a transaction. When a DTO requires association data, design the query and conversion boundary appropriately instead of simply changing `List` to `Streamable`.

## 9. Common Misconceptions

| Misconception | Consequence in the example | How to handle |
| --- | --- | --- |
| `and` deduplicates automatically | Employee ID 10 appears twice | Define a merge rule by `id` |
| Two sorted sources produce a sorted concatenation | Sequence `[10, 30, 10, 40]` is not ascending | Sort the final result if needed |
| `filter` adds a condition at the store | Inactive employees may already have been read | Move common conditions into the query when appropriate |
| `map` to DTO reduces fetched data | Entities are still loaded to build DTOs | Use query projections to reduce read data |
| Re-iterating returns cached results | Mappers may execute again | Collect into a collection when output must be reused |
| A supplier can return the same stream forever | Subsequent pass reuses a consumed stream | Supply a fresh stream from a valid source |
| Wrapping a collection creates a snapshot | Source mutations can appear in later passes | Copy the elements first if needed |
| Wrappers replace closing resource streams | Resource lifecycle goes unmanaged | Manage resources where opened and consumed |

All of these mistakes stem from attributing extra responsibilities to the wrapper. In the directory service, the queries determine input data; concatenation determines source order; merge logic determines uniqueness; the mapper determines DTO shape.

## 10. Self-Check Practice Exercise

Use the employee dataset from Section 2 to perform the following steps in order:

1. Fetch both results for department `DEV` and name containing `an`; record the ID order of each source.
2. Concatenate with `and` and collect the list of IDs to observe duplicate elements.
3. Filter `active` and map to `EmployeeCard`; explain why ID 10 still appears twice.
4. Merge by `id` keeping the first occurrence; compare the output with the two DTOs for IDs 10 and 40.
5. Change one employee to share the same name as another; determine why name is unsuitable as a deduplication key.
6. Create an empty source with `Streamable.empty()`; concatenate it with the remaining source and observe the output.
7. Iterate twice over a list-backed pipeline, then compare with a supplier returning the same stream.
8. Describe how to push the `active` condition and DTO field selection down into the query if the project needs to reduce read data.

The results stated in this lesson are explanations derived from hypothetical data, not test execution reports. When integrating with a real store, verify return types, query operators, and transaction requirements for the exact module and version your project uses.