# When to Use Query by Example in Spring Data Neo4j?

When building search APIs, users often enter only a few fields: name, status, code, or object type. Writing a separate repository method for every combination of filters quickly causes the number of methods to grow rapidly. **Query by Example (QBE)** solves this case by generating queries from a sample object (probe) and matching rules (matcher).

In Spring Data Neo4j, QBE is suitable for dynamic search queries based on simple entity properties. You create a sample entity, populate the fields to search for, configure an `ExampleMatcher`, and pass the `Example` to the repository. This reduces the need to write Cypher for basic filters, though it does not replace queries with complex conditions, range comparisons, or traversals across multiple relationships.

## 1. What Are the Components of Query by Example?

QBE has four main components:

| Component | Role |
|---|---|
| **Probe** | The sample domain object containing the values to match. |
| **ExampleMatcher** | Defines how to match: all or any conditions, string matching mode, case sensitivity, ignored properties, and null handling. |
| **Example** | Combines the probe and matcher into an immutable query condition. |
| **FetchableFluentQuery** | An API that allows customizing results such as sort, limit, projection, page, first, or all. |

For example, a `Person` probe with `status = "ACTIVE"` and `city = "Hanoi"` can be used to find people matching those conditions. Fields that are not assigned a value are generally excluded from the condition by default.

## 2. Repositories Supporting Query by Example

With Spring Data Neo4j, a repository extending `Neo4jRepository` gains QBE operations through the `QueryByExampleExecutor` mechanism.

Example entity:

```java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String firstName;
    private String lastName;
    private String status;
    private Integer age;
    private Boolean active;

    // Constructors, getters and setters
}
```

Repository:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

You can use methods such as:

```java
Iterable<Person> people = personRepository.findAll(example);
Optional<Person> one = personRepository.findOne(example);
long count = personRepository.count(example);
boolean exists = personRepository.exists(example);
```

`findAll` returns matching entities; `count` counts the number of results, and `exists` checks whether any result exists. Only use `findOne` when the probe is expected to match at most one entity. If there are multiple results, the single-result lookup throws an incorrect result size error.

## 3. Creating a Simple Probe and Example

A probe is an instance of the entity. Simply set the properties you want to use as criteria:

```java
Person probe = new Person();
probe.setFirstName("An");
probe.setStatus("ACTIVE");

Example<Person> example = Example.of(probe);

List<Person> people = personRepository.findAll(example);
```

With the default matcher, populated properties are matched exactly and combined such that all conditions must hold (`matchingAll`). In this example, results must have `firstName = "An"` and `status = "ACTIVE"`.

Properties with `null` values are ignored by default. Therefore, `lastName`, `age`, and `active` do not participate in the condition if the probe has not assigned them. `Example` is immutable: once created, if you need a different set of conditions, create a new probe or Example instead of treating Example as a query object that can be modified in place.

## 4. Matching All or Any Conditions

`ExampleMatcher.matchingAll()` requires all populated properties in the probe to match. This is the default mode and is suitable for searches with multiple simultaneous filters.

```java
Person probe = new Person();
probe.setStatus("ACTIVE");
probe.setActive(true);

Example<Person> example = Example.of(
    probe,
    ExampleMatcher.matchingAll()
);
```

Equivalent logic:

```text
status = 'ACTIVE' AND active = true
```

If you only require one of the conditions to match, use `matchingAny()`:

```java
Person probe = new Person();
probe.setStatus("ACTIVE");
probe.setLastName("Nguyen");

Example<Person> example = Example.of(
    probe,
    ExampleMatcher.matchingAny()
);
```

Equivalent logic:

```text
status = 'ACTIVE' OR lastName = 'Nguyen'
```

`matchingAny()` applies OR across the predicates generated from the probe. It does not provide syntax to create arbitrary nested groups such as `(A AND B) OR (C AND D)`. If your business logic requires such grouping, use `@Query` with Cypher and explicit parentheses.

## 5. Customizing String Matching

`ExampleMatcher` lets you set string matching rules globally or per individual property. Common types include:

| String matcher | Illustrated meaning |
|---|---|
| `EXACT` | Value must match exactly |
| `STARTING` | String starts with the probe value |
| `ENDING` | String ends with the probe value |
| `CONTAINING` | String contains the probe value |

Example finding people whose first name contains `an`, case-insensitively:

```java
Person probe = new Person();
probe.setFirstName("an");
probe.setStatus("ACTIVE");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "firstName",
        match -> match.contains().ignoreCase()
    );

Example<Person> example = Example.of(probe, matcher);
List<Person> people = personRepository.findAll(example);
```

Here, `firstName` uses contains matching and ignores case; `status` still uses exact matching by default. You can configure the matcher across the entire Example with `withStringMatcher(...)`, and then override a specific property with `withMatcher(...)`.

String matching capabilities and implementation depend on the datastore. With Spring Data Neo4j, verify the matcher types used on your project's SDN version and test against real data, especially when regex or special character rules are needed. Do not assume every string expression is handled identically across all stores.

## 6. Ignoring Properties and Handling Nulls

You can ignore one or more properties even when the probe has values set for them:

```java
Person probe = new Person();
probe.setFirstName("An");
probe.setLastName("Nguyen");
probe.setStatus("ACTIVE");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("lastName");

Example<Person> example = Example.of(probe, matcher);
```

In this example, `lastName` is excluded from the condition; only `firstName` and `status` are used.

By default, `null` properties in the probe are ignored. `withIncludeNullValues()` changes this rule so that null values are considered in the query condition:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIncludeNullValues();
```

Use this option carefully. In Neo4j, a `null` property value is typically equivalent to the property not existing on the node. Including all null fields in the probe can make the query overly broad or different from what the search form intended. For a specific requirement such as "find nodes without an email", consider explicit Cypher with `p.email IS NULL` to express the condition clearly.

Another note: QBE relies on nullability to determine whether a property participates in the condition. Primitive types like `int`, `long`, and `boolean` always have default values and therefore may always be included in the condition unless explicitly ignored with `withIgnorePaths`. For search probes, prefer wrapper types like `Integer`, `Long`, and `Boolean` to distinguish "no filter entered" from `0` or `false`.

## 7. Customizing One Property Without Affecting Others

Property-level configurations can override the matcher's default configuration. For example, if you want to search by first name case-insensitively starting with the input string, while still matching status exactly:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
    .withMatcher(
        "firstName",
        match -> match.startsWith().ignoreCase()
    );
```

Here, `firstName` is configured individually. Other string fields still inherit the default `EXACT` rule. This approach is useful when a form has multiple filters with different search behaviors.

An `ExampleMatcher` can be reused across multiple probes if the search rules are the same. The matcher itself is also an immutable configuration object following a builder API: each configuration call produces a new matcher, so be sure to retain the returned result from the configuration chain.

## 8. Pagination, Sorting, and Projections with the Fluent API

QBE does not only return full entities. `findBy(example, queryFunction)` provides a fluent API to limit the number of results, sort, paginate, or read projections.

Example interface projection:

```java
public interface PersonSummary {
    String getPersonId();
    String getFirstName();
    String getLastName();
}
```

Executing QBE and returning a page of results:

```java
Page<PersonSummary> page = personRepository.findBy(
    example,
    query -> query
        .as(PersonSummary.class)
        .page(PageRequest.of(
            0,
            20,
            Sort.by("lastName").ascending()
        ))
);
```

`as(PersonSummary.class)` selects the projection type; `page(...)` applies pagination and sorting. Intermediate and terminal operations must be called inside the query function passed to `findBy`.

You can fetch the first result in order:

```java
Optional<Person> first = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("lastName").descending())
        .first()
);
```

The fluent API also supports `all`, `first`, `one`, `count`, `exists`, `slice`, `scroll`, and `stream` depending on the Spring Data version. When using `stream()`, make sure to close the stream after processing because it holds read resources during traversal.

## 9. When Should You Use Query by Example?

QBE fits well when users can enter a set of simple filters, and the number of populated fields varies per request.

Suitable examples:

- Finding `Person` by one or more fields such as `firstName`, `lastName`, `status`.
- Admin forms that allow choosing arbitrary filters where conditions are combined with simple AND or OR.
- Searching by exact, starts-with, ends-with, or contains string matching when supported by the store.
- Wanting pagination, sorting, or projections from the same Example.
- Wanting to reduce the number of repository methods for many basic condition combinations.

QBE is especially useful when the probe directly reflects the searchable fields on an entity. It makes search code more readable because the sample object clearly shows the values provided by the user.

## 10. When Should You Not Use Query by Example?

QBE has several important limitations:

- It does not support nested Boolean conditional expressions or arbitrary complex logic grouping. Even though matchers can be configured by property path, QBE is not a tool for describing arbitrary traversal patterns or custom condition groups on a graph.
- It is not a general-purpose tool for comparison operators like `greater than`, `between`, arithmetic operations, or custom conditions across multiple properties.
- String matching capabilities depend on the datastore and version.
- It is not suitable for describing complex traversals across multiple relationships or business conditions on relationship properties.
- It does not replace Cypher aggregation, `OPTIONAL MATCH`, path traversal, or queries requiring graph shape control.

Choose the tool according to your needs:

| Need | Tool to consider |
|---|---|
| Simple filters from entity properties | Query by Example |
| A few conditions with clear operators like `GreaterThan`, `Between` | Derived query method |
| Conditions across multiple relationships or relationship properties | `@Query` with Cypher |
| Nested logic groups, aggregation, or path traversal | `@Query` or `Neo4jClient` |
| Custom results, DTOs, or special projections | `@Query`/`Neo4jClient` combined with an appropriate projection |

For example, if you need to find people aged 18 and older, QBE cannot directly express `>=`. You can use a derived query:

```java
List<Person> findByAgeGreaterThanEqual(Integer minimumAge);
```

If you need to find students enrolled in courses belonging to a department, with status and score stored on the relationship, use Cypher:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)-[:OFFERED_BY]->(d:Department)
WHERE d.departmentCode = $departmentCode
  AND e.status = $status
  AND e.score >= $minimumScore
RETURN s, e, c, d
```

This query clearly expresses the path and conditions on the relationship, which a simple probe cannot express well.

## 11. Example Service Creating an Example from Search Filters

In real applications, search requests often have many optional fields. You can convert the request into a probe and matcher in the service:

```java
public record PersonSearchRequest(
    String firstName,
    String lastName,
    String status
) {}
```

```java
public Page<Person> search(PersonSearchRequest request, Pageable pageable) {
    Person probe = new Person();
    probe.setFirstName(request.firstName());
    probe.setLastName(request.lastName());
    probe.setStatus(request.status());

    ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("personId", "age", "active")
        .withMatcher("firstName", match -> match.contains().ignoreCase())
        .withMatcher("lastName", match -> match.contains().ignoreCase());

    Example<Person> example = Example.of(probe, matcher);

    return personRepository.findBy(
        example,
        query -> query.page(pageable)
    );
}
```

The service translates optional fields from the request into a probe. Fields not entered are null and ignored by default. `status` is matched exactly; `firstName` and `lastName` use case-insensitive contains matching. Fields not part of the search form are added to `withIgnorePaths` to avoid accidentally participating in the condition if the entity has default values.

For production requests, validate and normalize input data before building the probe. For example, trim string whitespace, check lengths, limit page size, and only allow sorting by properties exposed by the public API.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| No results even when only one field is entered in the form | Another primitive in the probe has a default value and participates in the condition | Use wrapper types or `withIgnorePaths`. |
| Fewer results than expected | `matchingAll()` requires all populated properties to match | Check the probe; use `matchingAny()` if the business logic is simple OR. |
| String does not search with contains | Default matcher is exact or the store does not support the desired match mode | Configure `withMatcher` and test with the SDN version in use. |
| Null fields make the query too broad or too strict | Misunderstanding default null-ignoring behavior or enabling `withIncludeNullValues()` | Clarify whether null means "do not filter" or "property does not exist". |
| Cannot express an age condition above a threshold | QBE primarily uses exact matching for non-string types | Use a derived query or `@Query`. |
| Cannot filter by relationship properties | Probe is not a tool for describing arbitrary graph traversals | Use custom Cypher and named parameters. |
| `findOne` reports multiple results | Probe is not unique, yet the API requires a single result | Use `findAll`, `first`, or add a unique condition. |

## 13. Steps to Apply QBE

1. Identify the simple properties that the search form allows filtering on.
2. Create a probe from the corresponding entity and only set the fields entered by the user.
3. Use wrapper types for optional numeric/boolean fields to distinguish null from default values.
4. Choose `matchingAll()` or `matchingAny()` according to the business logic.
5. Configure string matchers, ignore paths, and null handling for each field as needed.
6. Choose `findAll`, `findOne`, `count`, `exists`, or the fluent API for pagination/projection.
7. Test empty probes, individual fields, multiple fields, uppercase/lowercase strings, and null values.
8. Switch to derived queries or Cypher when complex operators, logic groups, or relationship traversals are needed.

## 14. Takeaways

Query by Example in Spring Data Neo4j builds queries from a probe and an `ExampleMatcher`. It fits dynamic search forms with simple conditions on entity properties. By default, null properties are ignored and populated values are combined with AND; `matchingAny()` switches to OR. `ExampleMatcher` lets you ignore properties, customize string matching, set case sensitivity, and configure null handling.

QBE is not a general-purpose query language. It does not handle nested conditions, range comparisons, aggregations, or complex traversals across relationships well. Use derived queries for common property operators and custom Cypher when you need precise control over graph patterns, relationship properties, or condition groups.

## References

- [Spring Data Neo4j – Query by Example](https://docs.spring.io/spring-data/neo4j/reference/query-by-example.html)
- [Spring Data Neo4j – FAQ](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
