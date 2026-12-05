# Equality, Inequality, Range, and Temporal Comparisons

Spring Data Neo4j (SDN) lets you declare queries from repository method names. Instead of writing Cypher for every simple condition, you name the method after the properties and operators to use. Spring Data parses that name, generates an appropriate Neo4j query, and maps the results to entities or projections.

This lesson focuses on common comparisons: equals, not equals, greater than, greater than or equal to, less than, less than or equal to, within a range, and date/time comparisons. Mastering these naming rules helps you write readable repositories, while recognizing when derived queries are sufficient and when to switch to `@Query` for finer Cypher control.

## 1. Basic structure of a derived query

A derived query typically follows the structure:

```text
findBy + Property + Operator
```

Example:

```java
List<Movie> findByTitle(String title);
List<Movie> findByReleaseYearGreaterThan(Integer year);
```

`findBy` tells the repository to search for entities. `Title` and `ReleaseYear` are properties in the Java entity. `GreaterThan` is an operator recognized by Spring Data from the method name.

Suppose a movie entity has the following properties:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    private String status;

    private Integer releaseYear;

    private Integer rating;

    private LocalDate releaseDate;

    private LocalDateTime createdAt;
}
```

The repository can extend `Neo4jRepository`:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {
}
```

The following examples use this entity and repository. Constructors, getters, and setters are omitted to focus on query naming.

## 2. Equality comparisons

When no operator is specified, Spring Data defaults to equality. You can write `findByTitle`, `findByTitleIs`, or `findByTitleEquals`:

```java
List<Movie> findByTitle(String title);

List<Movie> findByTitleIs(String title);

List<Movie> findByTitleEquals(String title);
```

All of these express an equality condition on the `title` property. For strings, comparisons are case-sensitive by default. If you need case-insensitive matching, use `IgnoreCase`:

```java
List<Movie> findByTitleIgnoreCase(String title);
```

For numeric or status properties, the naming pattern is similar:

```java
List<Movie> findByStatus(String status);

List<Movie> findByReleaseYear(Integer releaseYear);
```

Conceptually equivalent Cypher example:

```cypher
MATCH (m:Movie)
WHERE m.title = $title
RETURN m;
```

Property names in derived queries must match the Java properties mapped by SDN. If the Java field uses `releaseYear` while the Neo4j property is renamed via `@Property("release_year")`, the method still uses `findByReleaseYear` because the parser relies on the Java model.

If a property is expected to be unique, enforce uniqueness in the database with an appropriate constraint. Do not use `Optional<Movie>` as a return type merely because you expect one result; only use `Optional` when business rules and data guarantee at most one entity.

## 3. Inequality comparisons

Use `Not` to find entities whose property value differs from the parameter:

```java
List<Movie> findByStatusNot(String status);

List<Movie> findByReleaseYearNot(Integer releaseYear);
```

Conceptually equivalent Cypher query example:

```cypher
MATCH (m:Movie)
WHERE m.status <> $status
RETURN m;
```

In Cypher, comparing against `null` produces an unknown value (`null`), not `true`. Therefore, `status <> 'ARCHIVED'` does not automatically include nodes lacking the `status` property. If business logic needs to handle missing properties, express the condition explicitly with `IsNull` or `IsNotNull` rather than expecting `Not` to include missing values.

```java
List<Movie> findByStatusIsNull();

List<Movie> findByStatusIsNotNull();
```

The names `findByStatusNull()` and `findByStatusNotNull()` are also valid keyword forms in Spring Data. Pick one consistent convention across your codebase for readability.

## 4. Greater than and less than comparisons

For ordered data types such as numbers, dates, and times, you can use these operators:

| Keyword | Meaning | Corresponding Cypher operator |
|---|---|---|
| `GreaterThan` / `IsGreaterThan` | Greater than | `>` |
| `GreaterThanEqual` / `IsGreaterThanEqual` | Greater than or equal to | `>=` |
| `LessThan` / `IsLessThan` | Less than | `<` |
| `LessThanEqual` / `IsLessThanEqual` | Less than or equal to | `<=` |

Example filtering movies with a rating greater than 8:

```java
List<Movie> findByRatingGreaterThan(Integer rating);
```

Filtering movies released from 2020 onward:

```java
List<Movie> findByReleaseYearGreaterThanEqual(Integer year);
```

Filtering movies with a rating less than 5:

```java
List<Movie> findByRatingLessThan(Integer rating);
```

Filtering movies released no later than 2010:

```java
List<Movie> findByReleaseYearLessThanEqual(Integer year);
```

When calling the methods, pass the boundary value:

```java
List<Movie> highlyRated = movieRepository.findByRatingGreaterThan(8);
List<Movie> recentMovies = movieRepository.findByReleaseYearGreaterThanEqual(2020);
```

Read the method name from left to right: which property is checked, which operator is applied, and which parameter serves as the comparison value. Use `GreaterThanEqual` when you need to include the boundary value itself; use `GreaterThan` when you only want values strictly greater.

## 5. Filtering within a range with Between

`Between` uses two parameters to find values falling within a range:

```java
List<Movie> findByReleaseYearBetween(Integer fromYear, Integer toYear);

List<Movie> findByRatingBetween(Integer minRating, Integer maxRating);
```

Example:

```java
List<Movie> movies = movieRepository.findByReleaseYearBetween(2015, 2022);
```

Conceptually, a `Between` range includes both endpoints, equivalent to greater than or equal to the first value and less than or equal to the second value:

```cypher
MATCH (m:Movie)
WHERE m.releaseYear >= $fromYear
  AND m.releaseYear <= $toYear
RETURN m;
```

Parameter order is critical: the first parameter is the lower bound, and the second is the upper bound. The application should validate `fromYear <= toYear` before calling the repository to prevent invalid business inputs.

Multiple conditions can be combined with `And`:

```java
List<Movie> findByReleaseYearBetweenAndRatingGreaterThanEqual(
        Integer fromYear,
        Integer toYear,
        Integer minRating);
```

This method finds movies within the release year range that have a minimum rating of `minRating`. Method names grow longer as conditions increase; if a query becomes hard to read or has multiple logical branches, consider `@Query` with explicit Cypher.

## 6. Comparing dates and times

Neo4j supports temporal types such as `DATE`, `LOCAL DATETIME`, and `ZONED DATETIME`. SDN maps corresponding Java types so repositories can compare date and time properties. Choose the type based on business semantics:

- `LocalDate`: calendar date without time or time zone, suitable for release dates or birth dates.
- `LocalDateTime`: local date and time without time zone; suitable when the domain genuinely operates on local wall-clock time.
- `Instant` or an appropriate offset/zoned type: an absolute point in time that must compare consistently across multiple time zones.

### Before and After

For a `releaseDate` property of type `LocalDate`, you can find movies released before or after a given date:

```java
List<Movie> findByReleaseDateBefore(LocalDate date);

List<Movie> findByReleaseDateAfter(LocalDate date);
```

`Before` expresses strictly less than the target date, while `After` expresses strictly greater than the target date. If you need to include the target date itself, use `LessThanEqual` or `GreaterThanEqual`:

```java
List<Movie> findByReleaseDateLessThanEqual(LocalDate date);

List<Movie> findByReleaseDateGreaterThanEqual(LocalDate date);
```

### Between with dates and times

With `createdAt` of type `LocalDateTime`, you can filter records within a range:

```java
List<Movie> findByCreatedAtBetween(
        LocalDateTime from,
        LocalDateTime to);
```

Invocation example:

```java
LocalDateTime from = LocalDateTime.of(2026, 1, 1, 0, 0);
LocalDateTime to = LocalDateTime.of(2026, 2, 1, 0, 0);

List<Movie> createdInJanuary = movieRepository.findByCreatedAtBetween(from, to);
```

When filtering events by month or day, a half-open interval `[from, to)` is often easier to use: match timestamps greater than or equal to the start of the period and strictly less than the start of the next period. This avoids constructing end-of-day timestamps like `23:59:59.999...` and avoids missing data with higher sub-second precision.

```java
List<Movie> findByCreatedAtGreaterThanEqualAndCreatedAtLessThan(
        LocalDateTime fromInclusive,
        LocalDateTime toExclusive);
```

Example filtering for January 2026:

```java
List<Movie> january = movieRepository
        .findByCreatedAtGreaterThanEqualAndCreatedAtLessThan(
                LocalDateTime.of(2026, 1, 1, 0, 0),
                LocalDateTime.of(2026, 2, 1, 0, 0));
```

If data represents global instants, standardize on storing and querying with a single time zone convention, typically UTC. Do not mix `LocalDateTime` representing local wall-clock time with UTC instants without explicit conversion.

## 7. Combining conditions with And and Or

Derived queries can combine multiple conditions with `And` or `Or`:

```java
List<Movie> findByStatusAndReleaseYearGreaterThanEqual(
        String status,
        Integer year);

List<Movie> findByReleaseYearLessThanOrRatingGreaterThan(
        Integer year,
        Integer rating);
```

The first method matches status and release years from the threshold onward. The second expresses a release year below the threshold or a rating above the threshold.

When mixing `And` and `Or`, expression grouping can be hard to read if the method name gets long. Do not rely on intuition to guess operator precedence; inspect the generated query or switch to `@Query` to write explicit conditions and logical parentheses.

Static sorting can be added with `OrderBy`:

```java
List<Movie> findByReleaseYearGreaterThanEqualOrderByReleaseYearAscTitleAsc(
        Integer year);
```

The method above filters by release year and sorts ascending by year and title. For sorting requirements that vary per request, use a `Sort` or `Pageable` parameter if supported by the repository signature and query type.

## 8. Quick reference table

| Need | Example method name |
|---|---|
| Equals | `findByStatus(String status)` |
| Explicit equals | `findByStatusIs(String status)` |
| Not equals | `findByStatusNot(String status)` |
| Greater than | `findByRatingGreaterThan(Integer rating)` |
| Greater than or equal | `findByReleaseYearGreaterThanEqual(Integer year)` |
| Less than | `findByRatingLessThan(Integer rating)` |
| Less than or equal | `findByReleaseYearLessThanEqual(Integer year)` |
| Within range | `findByReleaseYearBetween(Integer from, Integer to)` |
| Before date | `findByReleaseDateBefore(LocalDate date)` |
| After date | `findByReleaseDateAfter(LocalDate date)` |
| Date no later than bound | `findByReleaseDateLessThanEqual(LocalDate date)` |
| Date from bound onward | `findByReleaseDateGreaterThanEqual(LocalDate date)` |
| Null property | `findByStatusIsNull()` |
| Non-null property | `findByStatusIsNotNull()` |

## 9. When should you use @Query instead of a derived query?

Derived queries suit simple conditions, short names, and direct adherence to entity properties. Use `@Query` when:

- Conditions have multiple `AND`/`OR` branches and need explicit logical grouping.
- Queries traverse multiple relationships or need specific Cypher patterns.
- Aggregations like `count`, `avg`, `collect`, or complex projections are required.
- You need temporal functions, transformations, or Cypher expressions that cannot be expressed cleanly in a method name.
- The derived query name becomes too long, confusing, or hard to maintain.

Example writing conditions explicitly in Cypher:

```java
@Query("""
    MATCH (m:Movie)
    WHERE m.releaseYear >= $fromYear
      AND m.releaseYear <= $toYear
      AND m.rating >= $minRating
    RETURN m
    ORDER BY m.releaseYear, m.title
    """)
List<Movie> findMoviesInRange(
        @Param("fromYear") Integer fromYear,
        @Param("toYear") Integer toYear,
        @Param("minRating") Integer minRating);
```

With `@Query`, parameter names in Cypher must match the bound parameter values. The query must return a structure compatible with the result type; if returning a `Movie` entity, it needs to return the node and relationship data required for that mapping.

## 10. Notes on null, data types, and range boundaries

- Comparisons with `=` or `<>` in Cypher do not treat `null` as an ordinary value. Use `IsNull`/`IsNotNull` to express property existence explicitly.
- `GreaterThan` and `LessThan` exclude boundary values; `GreaterThanEqual` and `LessThanEqual` include boundary values.
- `Between` expresses a range with lower and upper bounds; specify the parameter order clearly and validate inputs.
- Comparisons are meaningful only when the property type and parameter type are compatible. Avoid storing years as strings if numeric comparison is needed.
- For time values, distinguish calendar dates, local times, and global instants. Normalize time zones before comparing data from different regions.
- If a property might not exist, clearly decide whether business rules should exclude those nodes or handle them separately.
- Inspect the query generated by your SDN version whenever you rely on a specific operator or temporal conversion.

## 11. Self-check

1. What comparison does `findByReleaseYear(2020)` express?
2. What is the difference between `GreaterThan` and `GreaterThanEqual`?
3. How does `findByReleaseYearBetween(2015, 2022)` handle the two endpoints?
4. Why does `findByStatusNot("ARCHIVED")` not necessarily include nodes missing the `status` property?
5. When filtering movies released before a date, should you use `Before` or `LessThanEqual` if you want to include the boundary date?
6. Why is a half-open interval `[from, to)` useful when filtering events by month?
7. When should a long derived query be replaced with `@Query`?
8. Why must the Java parameter type be compatible with the property type in Neo4j?

By understanding comparison keywords and how they map to properties, you can write derived queries for equality, inequality, numeric ranges, and dates/times, choose accurate boundary operators, and know when to use explicit Cypher in Spring Data Neo4j.
