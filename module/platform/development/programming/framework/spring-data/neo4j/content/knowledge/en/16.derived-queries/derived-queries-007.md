# Distinct, OrderBy, First, and Top Based on Version Capabilities

Spring Data Neo4j lets you create many repository queries from method names. Beyond the condition clause after `By`, a method name can also specify deduplication, sorting order, and maximum result count. The four keywords `Distinct`, `OrderBy`, `First`, and `Top` express these common requirements without needing custom Cypher for every case.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, and the `ACTED_IN` relationship to find people by the movies they acted in, sort movies by release year, and fetch the top few results.

These keywords are parsed by Spring Data Commons according to method-naming rules, while exact execution capabilities depend on the store and the Spring Data Neo4j (SDN) version your application uses. The current stable SDN 8.1.x reference documentation describes `Distinct`, `OrderBy`, `First`, and `Top`; when your project uses a different version, check the documentation for that specific version and test repository initialization at startup. [Defining Query Methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html) · [Repository Query Keywords](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-keywords-reference.html)

## 1. Derived query method name structure

A query method name typically has two parts:

```text
find [descriptive part and subject keywords] By [filter conditions] [sorting]
```

Example:

```java
List<Movie> findByReleasedGreaterThanOrderByReleasedDescTitleAsc(Integer year);
```

This name can be read in order:

1. `find`: query and return results.
2. `ByReleasedGreaterThan`: select only movies whose `released` is greater than the `year` parameter.
3. `OrderByReleasedDescTitleAsc`: sort by release year descending, then by title ascending.

The first `By` separates the subject and the predicate. `Distinct`, `First`, or `Top` can appear in the subject before `By`; `OrderBy` follows the conditions to declare a static ordering. Property names in the method are based on Java model properties and property paths recognized by Spring Data, not arbitrary Cypher variable names.

## 2. Distinct: returning only unique results

`Distinct` asks the query to return unique results. This keyword is useful when a query traversing relationships might produce multiple rows for the same root node.

For example, a person can act in multiple movies. When querying along the path from `Person` through `actedIn` to `Movie`, the same `Person` could appear multiple times if multiple relationships match the condition.

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
    private List<Movie> actedIn = new ArrayList<>();
}
```

The repository can declare:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    List<Person> findDistinctByActedInTitle(String title);
}
```

`ActedInTitle` describes the `actedIn.title` property path. `Distinct` ensures `Person` results are not duplicated when multiple paths match the same person.

Other naming variants can also be used:

```java
List<Person> findDistinctPeopleByNameContaining(String fragment);

List<Person> findPeopleDistinctByNameContaining(String fragment);
```

Words like `People` in the subject are purely descriptive; `Distinct` is the keyword that changes how the query behaves. Prefer readable names and follow a consistent naming convention across the team.

### 2.1. Distinct is not a uniqueness constraint

`Distinct` affects only the query results. It does not:

- Create a uniqueness constraint in Neo4j.
- Prevent the application from creating two nodes with the same `name`.
- Replace `count(DISTINCT ...)` in a custom Cypher aggregation query.
- Mean returning only distinct property values if the repository return type is an entity.

If you need to guarantee that each `Person` has a unique `personId`, create a constraint in Neo4j. If you need to return a list of distinct names or a custom projection, check supported projection types or write Cypher with `@Query`.

### 2.2. Distinct combined with First or Top

Spring Data supports combining limiting keywords with `Distinct` for stores that support distinct queries. Example:

```java
List<Person> findDistinctTop5ByActedInTitleOrderByNameAsc(String title);
```

The intent is to retrieve at most five unique `Person` entities who acted in movies matching the title, sorted ascending by name. Because distinct support must be confirmed per store and version, verify that the method generates a valid query in your specific SDN project. If unsupported or if results need a different definition, use `@Query` with an explicit `RETURN DISTINCT`.

## 3. OrderBy: static sorting in the method name

`OrderBy` declares a fixed sort order for a derived query. Basic syntax:

```text
OrderBy<Property>Asc
OrderBy<Property>Desc
```

Multiple criteria can be combined:

```java
List<Movie> findByReleasedGreaterThanOrderByReleasedDescTitleAsc(Integer year);
```

The query filters movies with a release year greater than `year`, then:

1. Sorts `released` descending (`Desc`) so newer movies come first.
2. When release years are tied, sorts `title` ascending (`Asc`) for a stable secondary order.

Repository example:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    List<Movie> findByReleasedGreaterThanOrderByReleasedDescTitleAsc(Integer year);

    List<Movie> findByTitleContainingOrderByReleasedDesc(String fragment);
}
```

If you omit `Asc` or `Desc`, do not rely on an implicit default order. Specify the sort direction so the method name clearly communicates the requirement.

### 3.1. Multiple sort criteria

Ordering is applied from left to right. Example:

```java
List<Movie> findByReleasedGreaterThanOrderByReleasedDescTitleAscMovieIdAsc(
        Integer year);
```

The precedence is `released DESC`, then `title ASC`, then `movieId ASC`. Tie-breaker criteria are helpful when multiple records share the same primary sort value, especially when the query also limits the number of results.

Method names can grow long with many criteria. If sort rules vary by screen or request parameter, use `Sort` instead of creating numerous nearly identical methods.

## 4. First and Top: limiting the number of results

`First` and `Top` can be used interchangeably to limit results. A number can be placed immediately after the keyword to specify the maximum count. If no number is given, the default limit is one result.

| Method name | Limit |
|---|---:|
| `findFirstByTitle(String title)` | 1 |
| `findTopByTitle(String title)` | 1 |
| `findFirst5ByTitle(String title)` | 5 |
| `findTop10ByTitle(String title)` | 10 |

Example finding the newest movie among movies sharing a title:

```java
Optional<Movie> findFirstByTitleOrderByReleasedDesc(String title);
```

Because `OrderByReleasedDesc` is present, the most recently released movie is chosen. Using `Optional<Movie>` clearly expresses the case where no result is found.

Example retrieving the three newest movies after a given year:

```java
List<Movie> findTop3ByReleasedGreaterThanOrderByReleasedDescTitleAsc(
        Integer year);
```

`Top3` caps the results at three; `OrderBy` determines which three come first.

### 4.1. Why First/Top should pair with OrderBy

If you write:

```java
Optional<Movie> findFirstByTitle(String title);
```

then the method limits the result to one, but does not specify which movie should be selected when multiple movies share the same title. Do not rely on the natural order of nodes in Neo4j.

If business rules want the newest movie, write:

```java
Optional<Movie> findFirstByTitleOrderByReleasedDescMovieIdAsc(String title);
```

`released DESC` picks the latest year; `movieId ASC` acts as a tie-breaker when multiple movies share the same year. This rule makes results deterministic.

## 5. Combining Distinct, OrderBy, First, and Top

These keywords can be combined in the same method subject and predicate if the store supports the corresponding features:

```java
List<Person> findDistinctTop5ByActedInTitleOrderByNameAsc(String title);
```

This can be read as:

- `find`: query a list.
- `Distinct`: remove duplicate `Person` results.
- `Top5`: at most five results.
- `ByActedInTitle`: filter through the `actedIn` relationship to Movie's `title` property.
- `OrderByNameAsc`: sort by name ascending.

To pick the right five people by name, the sort order must be clearly defined. Writing `Top5` without `OrderBy` caps the result set, but selection order is not guaranteed per business requirements.

## 6. Distinguishing static OrderBy from dynamic Sort

`OrderBy` hardcodes the sort criteria in the method name. `Sort` lets the caller pass the ordering at invocation time:

```java
List<Movie> findByReleasedGreaterThan(Integer year, Sort sort);
```

A service can call it as:

```java
List<Movie> newestFirst = movieRepository.findByReleasedGreaterThan(
        2000,
        Sort.by(
                Sort.Order.desc("released"),
                Sort.Order.asc("title")
        )
);
```

Choose `OrderBy` when the ordering is a fixed rule of the query. Choose `Sort` when different screens or use cases require different orderings. Property names in `Sort` must match mapped Java properties.

Do not pass both `Sort` and `Pageable` to the same method because `Pageable` already includes sorting information. Special parameter types also have specific combination rules depending on the Spring Data version.

## 7. Combining First/Top with Pageable and Limit

Starting in SDN 8.1.x, query methods documentation describes `Pageable`, `Sort`, and `Limit` parameters. `Top` can be combined with `Pageable`: `Top` sets an overall cap, while `Pageable` further restricts the page slice. Do not combine `Pageable` with `Limit` because both carry limit semantics; likewise, `First`/`Top` must not be mixed with a `Limit` parameter in the same method.

Example:

```java
Page<Movie> queryTop20ByReleasedGreaterThan(
        Integer year,
        Pageable pageable);
```

`Top20` caps the total result set at 20; `Pageable` selects a page within that cap. If you only need to check for a next page without needing total page counts, `Slice<Movie>` can be more suitable than `Page<Movie>`, since `Page` may require an extra count query to compute total results.

If your project's SDN version does not yet support the `Limit` parameter, or its current API differs from newer documentation, use the `First`/`Top` and `Pageable` syntax documented for that version. Never copy a method signature from newer documentation into an older project without checking dependency compatibility.

## 8. Reading and verifying method names

When a method name is long, break it down piece by piece before writing code:

```java
List<Movie> findTop3ByReleasedGreaterThanOrderByReleasedDescTitleAsc(
        Integer year);
```

| Part | Meaning |
|---|---|
| `find` | Query entities |
| `Top3` | Limit to at most three results |
| `By` | Start of condition clause |
| `ReleasedGreaterThan` | `released > year` |
| `OrderByReleasedDesc` | Release year descending |
| `TitleAsc` | Title ascending when years are equal |

Spring Data parses methods when the repository infrastructure initializes. Invalid property paths or unsupported syntax can cause the application context to fail right at startup. Therefore, add repository methods incrementally and verify startup rather than waiting until the first request runs.

## 9. When should you use @Query instead of a derived query?

Derived queries are suitable when filter conditions, ordering, and limits can be expressed clearly via entity properties. Switch to `@Query` or `Neo4jClient` when:

- The query needs multiple `MATCH` or `OPTIONAL MATCH` branches or complex graph patterns.
- Aggregations, `collect`, `count(DISTINCT ...)`, or custom projections are required.
- Exact placement of `DISTINCT`, `ORDER BY`, `SKIP`, and `LIMIT` in Cypher must be controlled.
- You need to query a relationship that has its own properties or multiple `WITH` steps.
- The method name becomes long, hard to read, or relies on subtle parser behavior.

Example explicit Cypher query:

```java
@Query("""
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    WHERE m.title = $title
    RETURN DISTINCT p
    ORDER BY p.name ASC
    LIMIT 5
    """)
List<Person> findTopFiveDistinctActorsForMovie(String title);
```

With `@Query`, you directly control the Cypher sent to Neo4j. Ensure the `RETURN` clause is compatible with the Java return type and variables are properly parameterized.

## 10. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Using `Top` or `First` without `OrderBy` | Results are capped, but order is undefined for business rules | Add sort criteria and tie-breakers when needed |
| Confusing `Distinct` with a uniqueness constraint | Duplicate-property nodes can still be created in the database | Create separate constraints for IDs/business properties |
| Using database property names instead of Java properties | Parser cannot find the property path | Use property names from the entity and mapping metadata |
| Writing an incorrect relationship path | Method fails to parse or queries the wrong path | Check the relationship field and target node property |
| Using `First` with an inappropriate return type | Hard to represent missing results | Use a single entity, `Optional<T>`, or collection as needed |
| Combining `Pageable` and `Sort` | Special parameters conflict | Put `Sort` inside `Pageable` |
| Combining `Pageable` and `Limit` | Two parameters both limit results | Pick one appropriate limiting mechanism |
| Assuming all versions support the same syntax | Repository may fail at initialization | Check version-specific docs and test startup |
| Using derived queries for overly complex graph traversals | Method name is hard to maintain, Cypher is hard to control | Use `@Query` or `Neo4jClient` |

## 11. Pre-use checklist

- Check the actual Spring Data Neo4j version resolved in your project.
- Confirm `Distinct`, `OrderBy`, `First`, and `Top` are supported by your version/store.
- Use exact Java property names and mapped relationship paths.
- Add an explicit `OrderBy` when using `First` or `Top`.
- Add tie-breaker sort fields so results stay deterministic when primary sort values match.
- Pick the right return type: `Optional<T>`, `T`, or `List<T>`.
- Do not confuse `Distinct` with a database uniqueness constraint.
- Do not combine mutually exclusive special parameters like `Pageable` with a separate `Sort` or `Limit`.
- Verify the repository initializes cleanly when the application context starts.
- Use `@Query` when finer Cypher control is needed.

## 12. Hands-on exercises

1. Write `findDistinctByActedInTitle(String title)` to find a unique list of people who acted in a movie.
2. Write `findByReleasedGreaterThanOrderByReleasedDescTitleAsc(Integer year)` to sort movies by year and title.
3. Write `findFirstByTitleOrderByReleasedDesc(String title)` returning `Optional<Movie>` and explain which movie is selected.
4. Write `findTop3ByReleasedGreaterThanOrderByReleasedDescTitleAsc(Integer year)` to fetch the three newest movies.
5. Combine `Distinct` and `Top` to query people across a relationship path; verify the method on your exact SDN version.
6. Replace static `OrderBy` with a `Sort` parameter to let callers choose the ordering.
7. Create a `@Query` method with `RETURN DISTINCT`, `ORDER BY`, and `LIMIT`; compare its readability with a derived query.
8. Intentionally misspell a property name in a method, observe the repository startup error, and fix it.

Upon completion, you should be able to break down the subject and predicate of a method name, understand how `Distinct` removes duplicate results, how `OrderBy` specifies ordering, and how `First`/`Top` limit returned rows. More importantly, you know how to check your SDN version's capabilities to choose an appropriate derived query or switch to explicit Cypher when deeper control is required.

## References

- [Spring Data Neo4j — Defining Query Methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j — Repository Query Keywords](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-keywords-reference.html)
- [Spring Data Neo4j 7.5 — Defining Query Methods](https://docs.spring.io/spring-data/neo4j/reference/7.5/repositories/query-methods-details.html)
