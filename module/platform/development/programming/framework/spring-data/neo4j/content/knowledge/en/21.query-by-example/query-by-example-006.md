# Finding, Counting, and Checking Existence via QueryByExampleExecutor

This lesson belongs to the **Query by Example** chapter of the **SPRING_DATA_NEO4J** module. When you need to find nodes matching a set of conditions built dynamically from input data, Spring Data Neo4j supports Query by Example (QBE). Instead of writing a repository method for every filter combination, the application creates a sample object (probe), configures an `ExampleMatcher`, and passes an `Example` to the repository.

`Neo4jRepository` already extends `QueryByExampleExecutor`, so a regular repository can directly use operations such as `findOne`, `findAll`, `count`, and `exists`. These operations use the same `Example`, allowing searching, counting results, and checking existence to share consistent matching rules.

## 1. QBE Consists of Probe, ExampleMatcher, and Example

QBE has three main components:

- **Probe:** a domain entity instance containing the values to use as criteria.
- **ExampleMatcher:** defines how matching works, such as AND/OR, string handling, case sensitivity, and properties to ignore.
- **Example:** combines the probe and matcher into an immutable query object.

For example, an application has a `Person` entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    private String city;

    private Boolean active;

    // constructors, getters and setters
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

`Neo4jRepository<Person, String>` already provides `QueryByExampleExecutor<Person>`. You do not need to redeclare this interface to use QBE.

Create a probe containing only the criteria to search for:

```java
import org.springframework.data.domain.Example;

Person probe = new Person();
probe.setCity("Hanoi");
probe.setActive(true);

Example<Person> example = Example.of(probe);
```

In this example, properties with `null` values are ignored by default. The search conditions will be based on `city` and `active`; `id` and `name` do not participate if they are `null`.

## 2. Default Probe Rules

QBE determines which properties participate in the condition based on the probe's values:

| Value in probe | Default |
|---|---|
| Reference property is `null` | Ignored, does not create a condition |
| Reference property has a value | Uses that value as a matching condition |
| String | Matched according to the store's default rule, usually exact unless another matcher is configured |
| Numeric, temporal, enum, and non-string types | Exact match |
| Primitives such as `int`, `boolean` | Always have a default value (`0`, `false`...), so they are included in the condition unless ignored |

For fields that might be omitted in a filter, prefer wrapper types such as `Integer` and `Boolean` instead of primitives. For example, `Boolean active = null` can be ignored; `boolean active` always has the value `false` if unassigned and may therefore accidentally filter by `false`.

If the probe has an ID, the ID is also a matched property. When you want to search by business fields and ignore the ID, configure `withIgnorePaths("id")`.

A probe with no conditions can generate a very broad query. The service should validate input and ensure the user provides at least one meaningful criterion before calling `findAll`, `count`, or `exists`.

## 3. matching() and matchingAny()

`ExampleMatcher.matching()` is the default mode: all populated conditions must match (AND).

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id");

Example<Person> example = Example.of(probe, matcher);
```

With `city = "Hanoi"` and `active = true`, results must satisfy both conditions.

If you only require one of the conditions to match (OR), use `matchingAny()`:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAny()
    .withIgnorePaths("id");

Example<Person> example = Example.of(probe, matcher);
```

With the same probe, results can be people in Hanoi or people with active status. `matchingAny()` produces a flat OR across declared conditions; it is not a tool for building complex logic groups such as `(city = 'Hanoi' AND active = true) OR (city = 'Da Nang' AND active = false)`.

## 4. Customizing String Matching

`ExampleMatcher` lets you configure matching modes globally or per individual property. Common string modes include:

| String matcher | Meaning |
|---|---|
| `EXACT` | Value equals the probe string exactly |
| `STARTING` | Value starts with the probe string |
| `ENDING` | Value ends with the probe string |
| `CONTAINING` | Value contains the probe string |
| `REGEX` | Matches using a regular expression if supported by the store |

Example finding people whose name contains `an`, case-insensitively:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Person probe = new Person();
probe.setName("an");

ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id", "city", "active")
    .withMatcher("name", match -> match.contains().ignoreCase());

Example<Person> example = Example.of(probe, matcher);
```

You can configure a default for all strings:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id")
    .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
    .withIgnoreCase();
```

Or specify how each property matches:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id")
    .withMatcher("name", match -> match.startsWith().ignoreCase())
    .withMatcher("city", match -> match.exact());
```

Per-property settings take precedence over the matcher's default settings. Supported string modes depend on the store and version; in particular, test regex and ignore-case before using them in production search features.

## 5. Ignoring Properties and Handling Nulls

`withIgnorePaths(...)` excludes fields from the condition even when the probe holds a value:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id", "internalNote");
```

By default, `null` properties do not participate in the condition. If you need to include nulls in the criteria, you can use `withIncludeNullValues()`:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIncludeNullValues();
```

Neo4j does not store properties with a `null` value; assigning null in Cypher means removing the property. Therefore, when using `withIncludeNullValues()`, verify the semantics of matching non-existent properties in your SDN version. Do not treat null as a string or numeric value stored on the node.

If business logic needs to distinguish between "field not sent" and "want to find nodes missing this field", a plain probe may not be explicit enough. Represent that intent in a search DTO and translate it into the appropriate matcher, or write a custom query to control explicit `IS NULL` conditions.

## 6. Finding One Result with findOne

`findOne(example)` returns `Optional<S>`:

```java
import java.util.Optional;

Optional<Person> person = personRepository.findOne(example);

if (person.isPresent()) {
    System.out.println(person.get().getName());
}
```

There are two cases to keep in mind:

- No results: returns `Optional.empty()`.
- More than one result: throws `IncorrectResultSizeDataAccessException`.

Therefore, only use `findOne()` when the criteria are expected to identify at most one entity. If you need to fetch an arbitrary single element among multiple results, sort and limit using the fluent API `findBy(..., q -> q.first())`. If business logic requires uniqueness, protect the key with a unique constraint in Neo4j; do not rely on `findOne()` to enforce uniqueness.

## 7. Finding All Results with findAll

`findAll(example)` returns a list of matching entities:

```java
List<Person> people = personRepository.findAll(example);
```

If there are no results, an empty list is returned. Do not assume result ordering if no `Sort` is provided.

Sorting by an entity property:

```java
import org.springframework.data.domain.Sort;

List<Person> people = personRepository.findAll(
    example,
    Sort.by(Sort.Direction.ASC, "name")
);
```

Paginating with `Pageable`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Person> page = personRepository.findAll(
    example,
    PageRequest.of(0, 20, Sort.by("name").ascending())
);
```

`Page` contains the page content along with pagination metadata such as page number, size, and total number of elements. When you only need a window of data without the total result count, consider `Slice` via the fluent API to avoid unnecessary total-count metadata queries.

## 8. Counting Results with count

`count(example)` returns the number of matching entities as a `long`:

```java
long totalPeople = personRepository.count(example);
```

This is the right choice when a screen needs the total result count, statistics, or dataset size checks. Do not call `findAll(example).size()` just to count, because that loads entities into the application when only a number is needed.

Service example:

```java
public long countPeopleInCity(String city) {
    Person probe = new Person();
    probe.setCity(city);

    Example<Person> example = Example.of(
        probe,
        ExampleMatcher.matching().withIgnorePaths("id")
    );

    return personRepository.count(example);
}
```

## 9. Checking Existence with exists

`exists(example)` returns a `boolean` indicating whether at least one entity matches the criteria:

```java
boolean hasActivePeople = personRepository.exists(example);
```

This is the right choice when you only need to decide whether data exists, such as checking before displaying a message or performing a business step. There is no need to load a list just to call `isEmpty()`.

Example checking whether a name is already in use:

```java
public boolean nameAlreadyUsed(String name) {
    Person probe = new Person();
    probe.setName(name);

    ExampleMatcher matcher = ExampleMatcher.matching()
        .withIgnorePaths("id", "city", "active", "internalNote");

    return personRepository.exists(Example.of(probe, matcher));
}
```

If this is a uniqueness check before creating data, you still need a unique constraint in Neo4j to handle concurrent requests. A separate `exists()` call followed by a `save()` call can encounter a race condition if two requests check before either writes data.

## 10. Using the Fluent API findBy to Customize Results

`QueryByExampleExecutor` provides `findBy(example, queryFunction)`. This API lets you combine conditions from the probe with sorting, limiting, projections, and result types.

Fetching the first person by ascending name:

```java
Optional<Person> firstPerson = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("name").ascending())
        .first()
);
```

Fetching at most 10 people:

```java
List<Person> firstTen = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("name"))
        .limit(10)
        .all()
);
```

Counting and checking existence with the same fluent query:

```java
long total = personRepository.findBy(example, query -> query.count());

boolean exists = personRepository.findBy(example, query -> query.exists());
```

`findBy` also supports `as(Projection.class)` to choose the result type and `project(...)` to limit which properties are read. Intermediate and terminal operations must be called inside the query function. Do not return the `FetchableFluentQuery` object itself outside, because the query object is only valid within the `findBy` call.

## 11. Combining Operations in a Service

A service can create an `Example` once and reuse it for searching, counting, and checking existence:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private final PersonRepository personRepository;

    public PersonSearchService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public List<Person> findByCityAndName(String city, String name) {
        Person probe = new Person();
        probe.setCity(city);
        probe.setName(name);

        ExampleMatcher matcher = ExampleMatcher.matching()
            .withIgnorePaths("id", "active", "internalNote")
            .withMatcher("name", match -> match.contains().ignoreCase());

        Example<Person> example = Example.of(probe, matcher);
        return personRepository.findAll(example, Sort.by("name"));
    }

    public Optional<Person> findUniqueByName(String name) {
        Person probe = new Person();
        probe.setName(name);

        Example<Person> example = Example.of(
            probe,
            ExampleMatcher.matching().withIgnorePaths("id", "city", "active", "internalNote")
        );

        return personRepository.findOne(example);
    }

    public long countByCity(String city) {
        Person probe = new Person();
        probe.setCity(city);

        Example<Person> example = Example.of(
            probe,
            ExampleMatcher.matching().withIgnorePaths("id", "name", "active", "internalNote")
        );

        return personRepository.count(example);
    }

    public boolean hasActivePeopleInCity(String city) {
        Person probe = new Person();
        probe.setCity(city);
        probe.setActive(true);

        Example<Person> example = Example.of(
            probe,
            ExampleMatcher.matching().withIgnorePaths("id", "name", "internalNote")
        );

        return personRepository.exists(example);
    }

    public Page<Person> findPage(Example<Person> example, int page, int size) {
        return personRepository.findAll(
            example,
            PageRequest.of(page, size, Sort.by("name"))
        );
    }
}
```

In this example, each method defines its own probe and fields to ignore. In real applications, you can extract `Example` construction into a dedicated component or factory to avoid duplicating matching rules across multiple endpoints.

## 12. Limitations of Query by Example

QBE is suited for simple filters created from probe values. It is not a general-purpose query language for all graph expressions.

- It does not support arbitrary nested condition groups such as `(A AND B) OR (C AND D)`.
- String matching support depends on the store; non-string types are typically matched exactly.
- It does not directly express arbitrary business operators such as `greater than`, `between`, complex `IN` sets, or computed expressions.
- It does not replace Cypher queries when multi-hop traversals, complex relationship filtering, aggregations, or specialized graph patterns are required.
- Nested property paths can be used to configure matchers when supported by the mapping and store, but that does not mean QBE supports arbitrary logic expressions on nested graphs.

When conditions exceed QBE's capabilities, use derived query methods, `@Query` with Cypher, or the Cypher DSL. Choose the tool according to condition complexity rather than forcing a single probe to represent all business logic.

## 13. Checking Performance and Correctness

QBE reduces query-building code, but does not automatically guarantee fast queries. During implementation:

1. Create indexes or unique constraints on properties frequently queried with exact matches.
2. Inspect `EXPLAIN`/`PROFILE` if the query uses many conditions or large datasets.
3. Consider the cost of `CONTAINING`, `ENDING`, regex, and ignore-case; these string matching modes can be more expensive than exact or prefix searches.
4. Use `exists(example)` when only a boolean is needed and `count(example)` when only a count is needed.
5. Use pagination or limits when the result list may be large.
6. Validate the probe to prevent an empty Example from unintentionally querying too broadly.
7. Test null cases, default primitives, multiple results for `findOne`, and OR matchers.

A test suite should create data with multiple combinations of `name`, `city`, and `active`, then verify that `findAll`, `count`, and `exists` on the same Example return consistent results. Also test `findOne` with 0, 1, and more than 1 result to verify the exception contract.

## 14. API Selection Guidelines

| Need | API to use | Result |
|---|---|---|
| Find exactly one entity, at most one result | `findOne(example)` | `Optional<T>`; throws if more than one |
| Find all matching entities | `findAll(example)` | List of entities |
| Find with sorting | `findAll(example, sort)` | Sorted list |
| Find paginated | `findAll(example, pageable)` | `Page<T>` |
| Count matching entities | `count(example)` | `long` |
| Check if at least one entity exists | `exists(example)` | `boolean` |
| Customize sort, limit, projection, or result | `findBy(example, queryFunction)` | Result type determined by fluent query |

`QueryByExampleExecutor` lets you reuse the same set of conditions across multiple needs: finding one entity, retrieving a list, counting, and checking existence. Build probes intentionally, configure matchers clearly, and choose the right API for the expected result. When query conditions become complex or require deep graph traversal, switching to Cypher expresses the logic more accurately.

## References

- [Spring Data Neo4j – Query by Example](https://docs.spring.io/spring-data/neo4j/reference/query-by-example.html)
- [Spring Data Neo4j – Neo4jRepository API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/Neo4jRepository.html)
- [Spring Data Commons – Query by Example](https://docs.spring.io/spring-data/commons/reference/query-by-example.html)
- [Spring Data Commons – QueryByExampleExecutor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/QueryByExampleExecutor.html)
