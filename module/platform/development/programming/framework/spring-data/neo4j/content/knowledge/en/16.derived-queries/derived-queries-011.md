# Reading Generated Cypher to Verify Business Semantics

Spring Data Neo4j (SDN) lets you write queries using repository method names, such as `findByStatusAndReleaseYearGreaterThanEqualOrderByReleaseYearAscTitleAsc`. Spring Data parses the method name, generates Cypher, and maps the results back to entities or projections. While concise, a method name only expresses intent at the Java level. To be sure the query enforces the right business rules, you need to know how to read the generated Cypher and check every part against real data.

Verification does not stop at `MATCH` and `WHERE`. Inspect the bound parameters, relationship directions, `null` conditions, sort ordering, result limits, and the `RETURN` structure SDN needs for entity mapping. Then confirm with integration tests and execution plans when a query needs tuning.

## 1. From method name to Cypher

Suppose an application manages movies with the entity:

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
}
```

The repository declares the query:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    List<Movie> findByStatusAndReleaseYearGreaterThanEqualOrderByReleaseYearAscTitleAsc(
            String status,
            Integer year);
}
```

Breaking down the method name:

| Name part | Meaning |
|---|---|
| `findBy` | Find matching entities |
| `Status` | `status` property |
| `And` | Combines two conditions with logical AND |
| `ReleaseYear` | `releaseYear` property |
| `GreaterThanEqual` | Value greater than or equal to parameter |
| `OrderByReleaseYearAscTitleAsc` | Sort ascending by year, then by title |

The expected business semantics are: retrieve movies whose status equals the passed value and whose release year is from the specified year onward, sorted ascending by year and title.

Conceptually equivalent Cypher logic could look like:

```cypher
MATCH (movie:Movie)
WHERE movie.status = $status
  AND movie.releaseYear >= $year
RETURN movie
ORDER BY movie.releaseYear ASC, movie.title ASC;
```

This is a logical illustration for reading and cross-checking, not a guarantee of the exact Cypher string every SDN version will emit. The actual query may contain aliases, property projection expressions, technical IDs, or expansions for mapping entities and relationships. When verifying, inspect the actual query produced by the exact application version you are running.

## 2. Why read the generated Cypher?

A method name can look reasonable while still failing to reflect the full business intent. Some bugs only show up when inspecting the query or results on representative data:

- Using `GreaterThan` when the rule requires including the threshold value itself.
- Using `Not` while forgetting that missing properties do not satisfy inequality comparisons.
- Traversing relationships in the wrong direction or with the wrong type.
- Combining `And` and `Or` with a different condition grouping than expected.
- Sorting before pagination using an unstable criterion.
- Returning insufficient data for entity mapping, or returning far more data than needed.
- Filter conditions are right, but the execution plan scans too many nodes or relationships.

Reading Cypher shifts the question from "does the method name look right?" to "what pattern is the database matching, which conditions is it applying, and what data is it returning?"

## 3. Enabling logging to observe queries

In development, you can raise log levels on the Spring Data Neo4j packages to observe mapping and query activity. Example Spring Boot configuration:

```yaml
logging:
  level:
    org.springframework.data.neo4j: DEBUG
    org.neo4j.driver: INFO
```

Exact logger names and log output can vary by SDN version, Neo4j Java Driver version, and logging configuration. If you do not see the Cypher statements yet, check the logging documentation for your exact version and the logger for the query execution component. Only raise to `TRACE` briefly when deep diagnostics are needed.

Run your observation steps in a local environment or integration test:

1. Enable the required log level.
2. Start the application against a test database.
3. Call the exact repository method under inspection.
4. Locate the log entry corresponding to that execution.
5. Record the Cypher statement and necessary parameters for verification.
6. Disable verbose logging once finished.

Do not enable sensitive parameter logging in production without a log-redaction policy. Queries can contain emails, names, tokens, or private business data. When sharing logs for review, mask personal data and credentials.

### Distinguishing the query string from parameters

Generated Cypher typically uses parameters rather than concatenating values into the string. Example:

```cypher
MATCH (m:Movie)
WHERE m.status = $status
  AND m.releaseYear >= $year
RETURN m;
```

Actual values are bound separately:

```text
status = "PUBLISHED"
year = 2020
```

When reading logs, verify both parts. A correct Cypher statement with misbound parameters or wrong types can still produce wrong results. Parameter binding also avoids concatenating user input directly into Cypher.

## 4. Reading Cypher clause by clause

When inspecting logs, analyze the query in this order:

```cypher
MATCH (m:Movie)
WHERE m.status = $status
  AND m.releaseYear >= $year
RETURN m
ORDER BY m.releaseYear ASC, m.title ASC
SKIP $skip
LIMIT $limit;
```

| Component | Question to check |
|---|---|
| `MATCH` | Does it match the right labels and node/relationship patterns? |
| `WHERE` | Are the properties, operators, and condition groupings right? |
| Parameters | Are values, types, and order bound accurately? |
| `RETURN` | Does it return nodes, relationships, or projections matching the return type? |
| `ORDER BY` | Does it sort in the right order and asc/desc direction? |
| `SKIP`, `LIMIT` | Is pagination accurate with a stable sort order? |

Not every derived query generates all of these clauses. For example, a query that does not request pagination will not necessarily include `SKIP` or `LIMIT`.

### Checking MATCH and labels

If a repository queries `Movie`, confirm the pattern uses the right label. A common bug is an entity using a label different from stored data, or legacy data having unnormalized labels. When `MATCH` finds no nodes, check the label before concluding the `WHERE` condition is wrong.

If the query includes relationships, read the full pattern:

```cypher
MATCH (a:Actor)-[:ACTED_IN]->(m:Movie)
```

This pattern only traverses from `Actor` to `Movie`. If business logic needs to find movies from an actor through a relationship stored in the opposite direction, inspect the direction in the generated Cypher and the entity's `@Relationship(direction = ...)` mapping.

### Checking WHERE and comparison boundaries

Cross-check operators against business language:

| Requirement | Cypher to look for |
|---|---|
| Greater than 8 | `rating > 8` |
| 8 or higher | `rating >= 8` |
| Less than 5 | `rating < 5` |
| No more than 5 | `rating <= 5` |
| From 2018 through the end of 2022 | `year >= 2018 AND year <= 2022` |

Test values right on the boundaries. If you only test values far from the boundary, tests can miss a mix-up between `>` and `>=`.

### Checking RETURN and mapping

A repository returning `Movie` must return data structured for SDN to map entities. When using projections, aliases in `RETURN` must match the projection's property or accessor names. For queries with relationships, verify that the data needed for mapping is included in the returned result.

Do not assume that returning a node loads all of its relationships. The returned structure and SDN's mapping rules determine the object graph built. If you only need a few fields for display, a projection is often more appropriate than loading a large entity graph.

## 5. Verifying operator semantics

Method names are merely declaration syntax. What matters is whether the Cypher and actual results match business rules.

### Equality and inequality

```java
List<Movie> findByStatus(String status);

List<Movie> findByStatusNot(String status);
```

The first method checks equality. The second checks inequality. In Cypher, comparing against a missing or `null` property does not evaluate to `true`. Therefore, `status <> $status` does not automatically include nodes lacking a `status` property.

If business logic requires "all movies not marked ARCHIVED, including movies without a status", the condition must express both cases, for example:

```cypher
MATCH (m:Movie)
WHERE m.status IS NULL OR m.status <> $status
RETURN m;
```

Test missing properties separately from empty-string properties. Those two states do not necessarily share the same business meaning.

### Value ranges

`Between` typically expresses an inclusive range at both endpoints. When reading Cypher, verify both lower and upper bounds use the expected operators. For time values, half-open intervals are often useful:

```cypher
WHERE event.createdAt >= $fromInclusive
  AND event.createdAt < $toExclusive
```

For example, filtering for March: the lower bound is the start of March 1, and the upper bound is the start of April 1. This avoids constructing end-of-day timestamps and avoids missing values with higher time precision.

### And and Or

Method names containing both `And` and `Or` can be hard to read. Inspect the Cypher to see how conditions are grouped. For example, these two meanings differ:

```cypher
WHERE m.status = $status
  AND (m.releaseYear >= $year OR m.rating >= $rating)
```

```cypher
WHERE (m.status = $status AND m.releaseYear >= $year)
   OR m.rating >= $rating
```

The first query requires status to always match. The second can return movies that do not match status if their rating meets the condition. When business expressions need explicit grouping, `@Query` is usually easier to review than an extremely long method name.

## 6. Verifying queries with relationships

Derived queries can reference properties of related objects when the model and naming rules allow. When querying across relationships, check:

- Labels of source and target nodes.
- Relationship type.
- Relationship direction.
- Which node holds the filtered property.
- Whether a single source node can match multiple paths.
- Whether results are duplicated because multiple paths satisfy the condition.

Business example: finding movies with at least one actor named An. Illustrative Cypher logic:

```cypher
MATCH (m:Movie)<-[:ACTED_IN]-(a:Actor)
WHERE a.name = $actorName
RETURN DISTINCT m;
```

`DISTINCT` matters if one movie has multiple relationships matching the condition. When reading the generated query, verify whether results need deduplication by movie node or whether business rules expect one row per credit. Do not add `DISTINCT` mechanically, as it can erase the distinction of individual relationship records.

If the repository method returns `List<Movie>`, test cases where the same movie is connected to multiple matching nodes or relationships. Confirm the element count and meaning of each element match the API contract.

## 7. Reading ORDER BY and pagination

Sorting is part of business semantics, especially when paired with pagination. Example:

```java
Page<Movie> findByStatus(String status, Pageable pageable);
```

When calling with `PageRequest`, check whether the query sorts by the exact property, direction, and limits. If data has many nodes sharing the same sort value, add a stable tie-breaker such as ID to prevent records from shifting across pages:

```java
PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("releaseYear"), Sort.Order.asc("id")));
```

Inspect `ORDER BY`, `SKIP`, and `LIMIT` in Cypher. Confirm the offset for page two is accurate and the page size never exceeds the requested limit. On continuously changing data, offset pagination can still shift results between calls; if you need to scan very large datasets stably, consider keyset/seek pagination using conditions on the sort key.

## 8. From Cypher to execution plans: EXPLAIN and PROFILE

Logically valid Cypher is not guaranteed to run efficiently. When tuning is needed, copy the observed query, preserve its structure, and substitute suitable test values for parameters. Then run `EXPLAIN` or `PROFILE` in Neo4j Browser, cypher-shell, or the corresponding admin tool.

```cypher
EXPLAIN
MATCH (m:Movie)
WHERE m.status = $status
  AND m.releaseYear >= $year
RETURN m;
```

`EXPLAIN` builds the execution plan without running the query. `PROFILE` executes the query and reports actual metrics such as rows per operator, database hits, and work performed. Because `PROFILE` actually runs the query, be careful with write statements and production data; prefer test environments or read-only queries.

When reading the plan, watch for:

- `NodeIndexSeek` or index lookup operators for selective conditions.
- `NodeByLabelScan`, which may be fine for small datasets, but needs review if the label has very many nodes.
- Sharp row expansion after `Expand`, which can indicate the query traverses too many relationships.
- `Filter` discarding many rows after already reading data, suggesting an index is needed or the query starting point should change.
- `Sort` on large result sets, which can consume significant resources.
- Large discrepancies between estimated and actual rows, which can affect plan selection.

Do not judge performance from a single run's timing. Use data close to production scale, repeat measurements, and verify appropriate indexes and constraints. `PROFILE` adds instrumentation overhead, so its timings do not necessarily match production application latency.

## 9. Writing integration tests to lock in semantics

Logs show the generated query, while integration tests verify that results match business rules on concrete data. Tests should create data covering matching, non-matching, missing-property, and exact-boundary cases.

Example testing a query for movies released from 2020 onward:

```java
@DataNeo4jTest
class MovieRepositoryTest {

    @Autowired
    MovieRepository movieRepository;

    @Test
    void findsPublishedMoviesFromInclusiveYear() {
        movieRepository.saveAll(List.of(
                new Movie("Old", "PUBLISHED", 2019),
                new Movie("At boundary", "PUBLISHED", 2020),
                new Movie("New", "PUBLISHED", 2024),
                new Movie("Draft", "DRAFT", 2024)
        ));

        List<Movie> result = movieRepository
                .findByStatusAndReleaseYearGreaterThanEqualOrderByReleaseYearAscTitleAsc(
                        "PUBLISHED", 2020);

        assertThat(result)
                .extracting(Movie::getTitle)
                .containsExactly("At boundary", "New");
    }
}
```

This example omits `Movie` constructors and getters; `@DataNeo4jTest` must be configured with a Neo4j test instance or Testcontainers. Data right on the 2020 boundary catches mix-ups between `>` and `>=`. The `DRAFT` movie verifies the status filter, while result ordering verifies `OrderBy`.

For queries with `Not`, include nodes missing the property. For temporal queries, create data right at the start of the period, just before the upper bound, and right on the upper bound. For relationships, create multiple matching paths to check for duplicate results. Tests should not assert only counts; assert the IDs or contents of each returned item.

## 10. Process for reviewing a derived query

When reviewing a repository method, proceed in order:

1. **Restate the requirement in business terms.** Identify the target entity, mandatory conditions, optional conditions, boundaries, and ordering.
2. **Read the method name.** Break down properties, operators, `And`/`Or`, sorting, and pagination.
3. **Observe the actual Cypher.** Enable logging in development and invoke the exact method.
4. **Inspect parameters.** Verify parameter names, values, data types, and binding order.
5. **Cross-check the pattern.** Confirm labels, relationship types, directions, and queried properties.
6. **Check results.** Inspect `RETURN`, entity/projection mapping, deduplication, sorting, and limits.
7. **Lock semantics with integration tests.** Include boundary data and missing-property cases.
8. **Evaluate execution plans when needed.** Use `EXPLAIN`/`PROFILE`, indexes, and representative data to locate costly steps.
9. **Choose the right abstraction.** Keep derived queries when names are short and clear; switch to `@Query` if logic is hard to express or requires Cypher control.

## 11. Common mistakes when reading generated Cypher

| Mistake | Consequence | How to handle |
|---|---|---|
| Reading only the method name without inspecting the query | Missing unexpected patterns or conditions | Observe actual Cypher on the running version |
| Reading only Cypher while ignoring parameters | Query is right, but results are wrong due to misbinding | Check both parameter values and types |
| Not testing exact boundary values | Mixing up `>` with `>=` or inclusive/exclusive ranges | Write tests for values equal to lower and upper bounds |
| Assuming `Not` includes missing properties | Overlooking Cypher's `null` semantics | Handle `IS NULL` explicitly if needed |
| Ignoring relationship direction | Finding no nodes or traversing the wrong path | Match `MATCH` against the model and direction |
| Ignoring `DISTINCT` and path multiplicity | May return multiple results for the same node | Decide whether the result unit is a node or relationship |
| Checking only that `RETURN` includes the node | Entities or projections may lack data needed for mapping | Confirm the returned structure matches the result type |
| Running `PROFILE` carelessly on production write queries | Executes unintended data mutations | Use a test environment or read-only queries |
| Sharing logs containing real data | Exposes personal info or sensitive data | Mask parameters and limit verbose logging |

## 12. Self-check

1. Why might the illustrative Cypher from a method name not match the exact query string emitted by SDN?
2. When inspecting logs, why check both the Cypher statement and the bound parameters?
3. How do you verify `GreaterThanEqual` generates an inclusive boundary condition?
4. Why does `status <> $status` exclude nodes missing the `status` property?
5. When querying across relationships, what elements in `MATCH` must be verified?
6. When is `DISTINCT` necessary, and when can it erase meaningful result distinctions?
7. What is the difference between `EXPLAIN` and `PROFILE`?
8. What test data should an integration test include to verify a derived query with range conditions?

When you can read generated Cypher and verify every condition against business requirements, you can review derived queries with confidence, catch boundary, `null`, relationship, and mapping bugs, and know when to optimize or switch to explicit Cypher in Spring Data Neo4j.
