# countQuery for Page and counting root entities accurately

When a Spring Data Neo4j repository returns `Page<T>`, the application receives both the current page's data and total element and total page metadata. With custom Cypher queries, SDN may need a separate count query declared via `countQuery` on `@Query`. That count query must accurately reflect the number of logical results the page represents.

A common pitfall in graph databases is that a root entity can appear across multiple rows after a `MATCH` over relationships. If the page returns `Person`, yet one person acted in multiple movies, the number of matched rows does not equal the number of people. This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on the graph data layer via node entities, relationships, repositories, and Cypher; the examples use `Person`, `Movie`, and `ACTED_IN` to clarify how to count root entities accurately.

## 1. Page needs to know the total element count

`Page<T>` contains the current page's data along with metadata such as:

- `getContent()`: elements on the page.
- `getNumber()`: zero-based current page index.
- `getSize()`: requested page size.
- `getNumberOfElements()`: actual number of elements on the current page.
- `getTotalElements()`: total elements matching the criteria across the entire result set.
- `getTotalPages()`: total number of pages based on page size.

To compute `totalElements`, a paginated query must know how many results exist without page limits. For derived queries, Spring Data can usually infer the count query. For custom Cypher via `@Query`, declare `countQuery` whenever an accurate total is needed and you cannot rely on default inference.

To visualize: suppose 37 people match the criteria, with 10 people per page. The first page has 10 elements, but `Page` also needs to know the total is 37 in order to compute `totalPages = 4`.

## 2. countQuery in @Query

SDN's `@Query` annotation has a `countQuery` attribute to declare the Cypher statement that counts total results. The count query executes separately from the page-fetching query; its result populates the total metadata on `Page`.

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query(
        value = """
            MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
            WHERE m.released >= $fromYear
            WITH DISTINCT p
            RETURN p
            ORDER BY p.name ASC, p.personId ASC
            """,
        countQuery = """
            MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
            WHERE m.released >= $fromYear
            RETURN count(DISTINCT p)
            """
    )
    Page<Person> findPeopleWithRecentCredits(
            @Param("fromYear") Integer fromYear,
            Pageable pageable);
}
```

In this example:

- `value` is the query fetching page content.
- `countQuery` is the query computing total matching people.
- Both queries use the same `m.released >= $fromYear` condition.
- `WITH DISTINCT p` ensures each person appears only once before pagination.
- `count(DISTINCT p)` counts distinct `Person` nodes rather than relationships or intermediate rows.
- `Pageable` supplies pagination information to the repository; there is no need to manually add `SKIP` and `LIMIT` to this query.

Parameters used in `value` and `countQuery` must be declared consistently. Use explicit `@Param` annotations to avoid depending on whether the compiler preserves parameter names.

## 3. Why can count(*) miscount entities?

Consider the graph:

```mermaid
flowchart LR
    P1[Person A] -->|ACTED_IN| M1[Movie 1]
    P1 -->|ACTED_IN| M2[Movie 2]
    P1 -->|ACTED_IN| M3[Movie 3]
    P2[Person B] -->|ACTED_IN| M1
    P3[Person C] -->|ACTED_IN| M2
```

The query:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p;
```

produces one row per `Person`–`Movie` pair. In the data above, `Person A` appears three times; `Person B` and `Person C` each appear once. There are 5 rows, yet only 3 distinct `Person` nodes.

If `Page<Person>` uses `count(*)`, the total may be 5 even though the logical content has only 3 people. `count(p)` also counts `p` values per row, because the same node can appear multiple times. To count unique root nodes, use:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN count(DISTINCT p) AS totalPeople;
```

`count(DISTINCT p)` counts each `Person` node once in the result set, regardless of how many relationships or matching paths that node appears on.

## 4. Deduplicate both page content and total count

A common mistake is fixing only `countQuery` to `count(DISTINCT p)` while leaving the page query returning duplicate rows:

```cypher
// Incorrect for Page<Person> if one person matches multiple movies.
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
RETURN p
ORDER BY p.name;
```

In that case, even if `totalElements` is counted accurately, the page content can still contain the same person multiple times. One person can occupy multiple slots on the same page, causing fewer unique entities than the page size and throwing off subsequent pages.

Deduplicate root nodes before applying pagination:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
WITH DISTINCT p
RETURN p
ORDER BY p.name ASC, p.personId ASC;
```

And use the matching count statement:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
RETURN count(DISTINCT p);
```

The two parts have distinct responsibilities:

- The page query produces exactly one row per root entity before SDN applies page limits.
- `countQuery` accurately counts the root entities across the entire matching set.

You cannot use a correct count query to compensate for a page-content query that still contains duplicates.

## 5. Keeping countQuery predicates identical to the main query

`countQuery` must count the exact result set represented by the page query. Conditions that alter the entity set must be kept consistent:

- Matched labels and relationship types.
- `WHERE` conditions on nodes, relationships, or properties.
- Filter conditions by tenant, status, access permissions, or time range.
- `EXISTS`, `OPTIONAL MATCH`, and `WITH` steps that change which nodes are selected.
- Aggregate filter conditions if they determine which entities appear on the page.

For example, a page query selecting only people with at least one movie released from `$fromYear`:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
WITH DISTINCT p
RETURN p
ORDER BY p.name ASC, p.personId ASC;
```

The count query must keep the same condition:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
RETURN count(DISTINCT p);
```

If you omit `WHERE m.released >= $fromYear` from `countQuery`, the total will include people with no movies in the requested timeframe. If you add an extra condition only in `countQuery`, metadata may be smaller than the actual result count.

`ORDER BY`, `SKIP`, and `LIMIT` do not belong in the overall count query: they only sort or slice a page without changing the number of matching entities across the entire result set. Do not copy page limits into `countQuery`.

## 6. Counting root nodes across multiple relationship branches

A query may expand multiple branches from the same node. For example, finding people who both acted in and directed movies:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(acted:Movie)
MATCH (p)-[:DIRECTED]->(directed:Movie)
WHERE acted.released >= $fromYear
RETURN p;
```

If one person acted in 3 movies and directed 2 movies, joining the two branches can produce up to 6 row combinations for that person. `count(*)` counts combinations, not people.

With `Page<Person>`, you can write:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(acted:Movie)
MATCH (p)-[:DIRECTED]->(directed:Movie)
WHERE acted.released >= $fromYear
WITH DISTINCT p
RETURN p
ORDER BY p.name ASC, p.personId ASC;
```

And:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(acted:Movie)
MATCH (p)-[:DIRECTED]->(directed:Movie)
WHERE acted.released >= $fromYear
RETURN count(DISTINCT p);
```

Here `DISTINCT p` eliminates duplicates caused by the Cartesian product across relationship branches. If business rules only require people who have at least one acting credit and at least one directing credit, consider `EXISTS` to avoid row multiplication:

```cypher
MATCH (p:Person)
WHERE EXISTS {
    MATCH (p)-[:ACTED_IN]->(acted:Movie)
    WHERE acted.released >= $fromYear
}
AND EXISTS {
    MATCH (p)-[:DIRECTED]->(:Movie)
}
RETURN p
ORDER BY p.name ASC, p.personId ASC;
```

Because the query starts from each `Person` node and uses `EXISTS` to check conditions, each person produces only one row. The count query can simply compute `count(p)` with the same `EXISTS` conditions. Which formulation is clearer and performs better should be verified using `EXPLAIN` or `PROFILE` on real data.

## 7. Counting accurately when using OPTIONAL MATCH

`OPTIONAL MATCH` preserves the root node even when no matching relationship exists; unmatched variables evaluate to `null`. This affects `count(*)`, `count(expression)`, and how the entity set is determined.

For example, suppose you want to paginate all `Person` nodes, including people who have not appeared in any movie, and count each person's movies:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
WITH p, count(DISTINCT m) AS movieCount
RETURN p, movieCount
ORDER BY p.name ASC, p.personId ASC;
```

If the repository returns a DTO containing `Person` and `movieCount`, the count query needs to count all `Person` nodes after applying any filters on the person set. For example, with no additional filter:

```cypher
MATCH (p:Person)
RETURN count(p);
```

Do not use `count(m)` to count people: people without movies will have `m = null` and be excluded. Likewise, do not use `count(*)` after `OPTIONAL MATCH` as an entity count if one person can have multiple movies, because that person's row count will still exceed one.

If a filter condition depends on the relationship, place the condition in the right location. For example, if you want to keep people without movies and only count movies from `$fromYear`, place the condition inside the `OPTIONAL MATCH` pattern or an appropriate aggregate expression; placing `WHERE m.released >= $fromYear` where `null` rows get filtered out turns the optional match into a mandatory filter.

## 8. Page containing DTOs grouped by movie

Not every `Page<T>` counts `Person` nodes. `T` can be a DTO representing a group. If the query returns one row per movie along with its actor count, the total to count is the number of movies in the grouped set, not the number of `ACTED_IN` relationships.

Content query:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
WITH m, count(DISTINCT p) AS actorCount
RETURN m.movieId AS movieId,
       m.title AS title,
       actorCount
ORDER BY title ASC, movieId ASC;
```

Count query for one row per movie node:

```cypher
MATCH (:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
RETURN count(DISTINCT m);
```

Here:

- Page content consists of groups keyed by `m`.
- `actorCount` is an aggregated value within each group.
- `count(DISTINCT m)` counts unique movies, matching the number of `MovieSummary` DTOs.
- `count(*)` over the input relationships would count credits, not groups/movies.

If groups are defined by multiple expressions, the count query must count the number of unique group combinations. You can construct the group set via `WITH DISTINCT` or a subquery and then count the group rows, rather than counting raw input rows.

For example, counting unique combinations of person and release year:

```cypher
CALL {
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    WHERE m.released >= $fromYear
    RETURN DISTINCT p.personId AS personId, m.released AS releaseYear
}
RETURN count(*) AS totalGroups;
```

This query counts unique `(personId, releaseYear)` combinations. Ensure the subquery describes the exact same group set as the page-content query.

## 9. Complete example with PageRequest

Repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query(
        value = """
            MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
            WHERE m.released >= $fromYear
            WITH DISTINCT p
            RETURN p
            ORDER BY p.name ASC, p.personId ASC
            """,
        countQuery = """
            MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
            WHERE m.released >= $fromYear
            RETURN count(DISTINCT p)
            """
    )
    Page<Person> findPeopleWithRecentCredits(
            @Param("fromYear") Integer fromYear,
            Pageable pageable);
}
```

Service:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Person> page = personRepository.findPeopleWithRecentCredits(
        2000,
        PageRequest.of(0, 10, Sort.unsorted())
);

long totalPeople = page.getTotalElements();
int totalPages = page.getTotalPages();
```

In this example, the ordering is statically declared in Cypher, so `Sort.unsorted()` avoids requesting an additional dynamic order. If you want callers to control sorting, design the query and Pageable accordingly while ensuring the final order still includes a unique secondary criterion for deterministic pagination.

Do not manually insert `SKIP` and `LIMIT` into `value` when already using the repository pagination mechanism with `Pageable`, unless you have an explicitly controlled custom query design. If both the framework and the Cypher statement apply limits, results can be sliced twice or offset incorrectly.

## 10. Page, Slice, and List: choosing what fits

| Return type | Metadata | Total counting requirement |
|---|---|---|
| `Page<T>` | Current page, total elements, total pages | Needs total count to provide `totalElements` and `totalPages` |
| `Slice<T>` | Current page and whether a next page exists | Does not need total count across all results; custom query behavior should be checked against your SDN version |
| `List<T>` with `Pageable` | Only the list within the page range | Does not create total metadata of `Page` |

If the UI needs to show "page 2 of 8" or total results, `Page<T>` fits. If it only needs a "Show more" button, `Slice<T>` can avoid total counting overhead. If you only need to bound results with a `Pageable` without metadata, `List<T>` is a simple option.

A count query is an extra query that adds a network round trip and computation cost. For large graphs or many relationship branches, consider writing a leaner dedicated count query while preserving the exact result-set semantics.

## 11. Deterministic ordering when paginating

Offset pagination relies on row order. Without `ORDER BY`, Neo4j does not guarantee result order; two calls for the same page can return different elements. When multiple nodes share the same `name`, sorting only by `name` still leaves their relative order unspecified.

Add a unique secondary key:

```cypher
RETURN p
ORDER BY p.name ASC, p.personId ASC;
```

`personId` is the unique business ID of `Person`, thus creating a deterministic order when names match. If using internal IDs, consider the stability and mutability of that identifier type; business IDs are generally better suited for reproducible pagination ordering.

Deterministic ordering does not completely solve data changing between two requests. If nodes are added or deleted while a user navigates pages, offsets can shift and cause duplicated or skipped elements. For continuously updated datasets, consider keyset/seek pagination or a snapshot strategy suited to the business domain.

## 12. Verifying countQuery with test data

Create data where one person participates in multiple movies to verify the difference between row counting and entity counting:

```cypher
CREATE
  (a:Person {personId: 'P-A', name: 'Person A'}),
  (b:Person {personId: 'P-B', name: 'Person B'}),
  (c:Person {personId: 'P-C', name: 'Person C'}),
  (m1:Movie {movieId: 'M-1', released: 2001}),
  (m2:Movie {movieId: 'M-2', released: 2002}),
  (m3:Movie {movieId: 'M-3', released: 2003}),
  (a)-[:ACTED_IN]->(m1),
  (a)-[:ACTED_IN]->(m2),
  (a)-[:ACTED_IN]->(m3),
  (b)-[:ACTED_IN]->(m1),
  (c)-[:ACTED_IN]->(m2);
```

Count rows and count people:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= 2000
RETURN count(*) AS matchedRows,
       count(p) AS personValues,
       count(DISTINCT p) AS uniquePeople;
```

Expected results: `matchedRows = 5`, `personValues = 5`, `uniquePeople = 3`. When running `Page<Person>`, the correct total is 3 and the page query must also return at most three non-duplicate people.

You can fetch pages of size 2:

```java
Page<Person> first = repository.findPeopleWithRecentCredits(
        2000, PageRequest.of(0, 2));
Page<Person> second = repository.findPeopleWithRecentCredits(
        2000, PageRequest.of(1, 2));
```

Verify:

- `first.getTotalElements()` and `second.getTotalElements()` are both 3.
- The first page has 2 unique people.
- The second page has 1 unique person.
- No person appears on both pages.
- `getTotalPages()` equals 2.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `count(*)` when `MATCH` multiplies the root node | `totalElements` is larger than the number of unique entities | Use `count(DISTINCT root)` |
| Fixing only countQuery without deduplicating the page query | Page content still contains duplicate entities | Use `WITH DISTINCT root` before `RETURN` and pagination |
| Omitting `WHERE` conditions from countQuery | Total count mismatches the page result set | Keep the same predicates in both queries |
| Putting `SKIP`/`LIMIT` into countQuery | Counts a single page instead of all results | Remove page limits from countQuery |
| Counting relationships instead of nodes | Total equals edge/credit count instead of entity count | Identify type `T` and count the corresponding root nodes |
| Counting root nodes when Page contains grouped DTOs | Total groups mismatch node count | Count group keys or rows after grouping |
| Using `count(m)` to count source nodes after OPTIONAL MATCH | Excludes entities without target nodes | Count root or an expression matching business semantics |
| Missing ORDER BY or missing tie-breaker | Pages can duplicate or skip elements | Sort by multiple criteria ending with a unique key |
| Using Page when total count is not needed | Incurs unnecessary count query cost | Consider Slice or List |

## 14. Page and countQuery design checklist

- Clearly identify whether `T` in `Page<T>` is a node entity or a DTO/group.
- Determine whether the query produces one row per root entity or multiple rows per entity.
- If an entity can repeat, deduplicate before paginating.
- Write `countQuery` to count the exact same logical result set.
- Use `count(DISTINCT root)` when counting root entities across relationships that can multiply rows.
- Keep identical filter, tenant, access permission, and relationship conditions in both queries.
- Do not include page `ORDER BY`, `SKIP`, or `LIMIT` in countQuery.
- For grouped DTOs, count the groups rather than input rows.
- Use consistent parameter names across `value`, `countQuery`, and the Java method.
- Add deterministic `ORDER BY` with a unique secondary key.
- Test with data where a single root node connects to multiple target nodes.
- Consider `Slice` or `List` if the total count across all results is not required.
- Use `EXPLAIN`/`PROFILE` to evaluate the cost of the page query and count query separately.

## 15. Hands-on exercise

1. Write a `Page<Person>` repository method finding people who appeared in movies released from a given year; declare `countQuery` using `count(DISTINCT p)`.
2. Create data with one person acting in three movies and two others acting in one movie each; compare `count(*)`, `count(p)`, and `count(DISTINCT p)`.
3. Remove `WITH DISTINCT p` from the page-content query and observe one person appearing multiple times even though `countQuery` remains correct.
4. Write a query with two branches `ACTED_IN` and `DIRECTED`; explain why row count can grow as the product of relationship counts.
5. Rewrite the multi-branch query using `EXISTS` to avoid row multiplication and compare the count query.
6. Use `OPTIONAL MATCH` to also return people with no movie credits; design a count query counting all matching people.
7. Create `Page<MovieSummary>` with one row per movie; write a count query counting unique movies instead of credits.
8. Test pagination when sorting only by `name`, then add `personId` as a tie-breaker and compare stability.
9. Switch from `Page` to `Slice` for a "Show more" screen and identify which metadata is no longer provided.

Upon completion, you should be able to distinguish Cypher row counts from the entity or group counts represented by `Page<T>`. `countQuery` must count the exact logical result set, while the page query must eliminate duplicate root entities before paginating. Both conditions are required for `totalElements`, page content, and subsequent pages to remain consistent.

## References

- [Spring Data Neo4j — @Query API 8.0.x](https://www.springframework.org/spring-data/data-graph/docs/8.0.x/api/org/springframework/data/neo4j/repository/query/Query.html)
- [Spring Data Neo4j — @Query API 7.5.x](https://docs.spring.io/spring-data/neo4j/reference/7.5/api/java/org/springframework/data/neo4j/repository/query/Query.html)
- [Spring Data Neo4j — Paging and Sorting](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Neo4j Cypher Manual — Aggregating functions and count()](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/)
- [Neo4j Cypher Manual — ORDER BY](https://neo4j.com/docs/cypher-manual/current/clauses/order-by/)
- [Neo4j Cypher Manual — SKIP](https://neo4j.com/docs/cypher-manual/current/clauses/skip/)
