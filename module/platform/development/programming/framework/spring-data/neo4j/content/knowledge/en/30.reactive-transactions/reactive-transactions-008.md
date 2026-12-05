# Reactive Pagination with Cypher and a Separate Count When Needed

When a graph query returns many results, a reactive application needs to limit how many rows are read per call. With Spring Data Neo4j (SDN), you can write Cypher using `ORDER BY`, `SKIP`, and `LIMIT`, receive the content as a `Flux<T>`, and combine a separate count query if the UI requires the total number of elements. This keeps the processing flow reactive from the database to the service and gives you precise control over how pagination works on the graph.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, and `ACTED_IN` to paginate people by movie criteria, accurately count root nodes after traversals that may multiply rows, and choose between `Page`, `Slice`, and keyset pagination.

## 1. What parts make up reactive pagination?

A page of data can contain two kinds of information:

- **Content:** the entities or DTOs within the current page scope.
- **Metadata:** page number, page size, offset, whether a next page exists, and total result count.

In reactive queries, the content is typically emitted as a `Flux<T>`. If you need to package the result as a page with metadata, the service can collect the exact number of rows for one page and wrap that list in a `PageImpl<T>` or `SliceImpl<T>`, returning `Mono<Page<T>>` or `Mono<Slice<T>>`.

| Result type | Content | Metadata |
|---|---|---|
| `Flux<T>` | Emits each element via reactive streams | No page number or total count |
| `Mono<List<T>>` | A collected list | Content only |
| `Mono<Slice<T>>` | Page content | Has `hasNext`, no total count |
| `Mono<Page<T>>` | Page content | Has `totalElements`, `totalPages`, and page details |

`Page` and `Slice` are synchronous result wrappers from Spring Data Commons; wrapping them inside `Mono` preserves the reactive contract of the service method. `ReactiveNeo4jOperations` provides `findAll(...)` returning `Flux<T>` and `count(...)` returning `Mono<Long>`, making it suitable for combining both queries without blocking the flow with `block()`.

## 2. Why write explicit pagination Cypher?

In a graph query, a single node can appear across multiple intermediate rows when `MATCH` traverses relationships. If the goal is to paginate `Person` nodes, duplicates of `Person` must be eliminated before applying `SKIP` and `LIMIT`.

Example finding people who acted in movies released from the year 2000 onward:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
WITH DISTINCT p
RETURN p
ORDER BY p.name ASC, p.personId ASC
SKIP $skip
LIMIT $limit;
```

`WITH DISTINCT p` ensures each person occupies only one position in the result set before pagination. Without `DISTINCT`, a person who acted in three matching movies could appear three times and take up three slots on the same page.

The `$skip` and `$limit` parameters are bound from code. For the first page of size 20, `skip = 0`, `limit = 20`; for the second page, `skip = 20`, `limit = 20`.

## 3. A stable sort order is mandatory

Neo4j does not guarantee row ordering if a query has no `ORDER BY`. When paginating, sort by one or more meaningful business properties, and include a unique secondary key as a tie-breaker.

```cypher
RETURN p
ORDER BY p.name ASC, p.personId ASC
SKIP $skip
LIMIT $limit;
```

In this example, multiple people may share the same `name`; the unique `personId` determines a consistent order among them. Sorting only by name can cause nodes with identical names to swap positions between queries.

If sorting is user-selectable, do not concatenate property names or `ASC`/`DESC` directly from the request into Cypher. Map selections through an allowlist in the application and interpolate only validated identifiers. Filter values, offset, and limit should still be passed as named parameters.

## 4. Paginating entities with ReactiveNeo4jOperations

`ReactiveNeo4jOperations` provides these overloads:

- `findAll(cypher, parameters, domainType)` returning `Flux<T>`.
- `count(cypher, parameters)` returning `Mono<Long>`.

Therefore, you can inject this abstraction into a service and use dedicated Cypher queries for both content and count:

```java
import java.util.List;
import java.util.Map;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.neo4j.core.ReactiveNeo4jOperations;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import reactor.core.publisher.Mono;

@Service
public class PersonPagingService {

    private static final String PAGE_QUERY = """
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE m.released >= $fromYear
        WITH DISTINCT p
        RETURN p
        ORDER BY p.name ASC, p.personId ASC
        SKIP $skip
        LIMIT $limit
        """;

    private static final String COUNT_QUERY = """
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE m.released >= $fromYear
        RETURN count(DISTINCT p)
        """;

    private final ReactiveNeo4jOperations neo4j;

    public PersonPagingService(ReactiveNeo4jOperations neo4j) {
        this.neo4j = neo4j;
    }

    @Transactional(readOnly = true)
    public Mono<Page<Person>> findPeopleWithRecentCredits(
            int fromYear,
            Pageable pageable) {

        if (pageable == null || pageable.isUnpaged()) {
            return Mono.error(new IllegalArgumentException(
                "A paged Pageable is required"
            ));
        }

        Map<String, Object> pageParameters = Map.of(
            "fromYear", fromYear,
            "skip", pageable.getOffset(),
            "limit", pageable.getPageSize()
        );

        Map<String, Object> countParameters = Map.of(
            "fromYear", fromYear
        );

        Mono<List<Person>> content = neo4j
            .findAll(PAGE_QUERY, pageParameters, Person.class)
            .collectList();

        Mono<Long> total = neo4j.count(COUNT_QUERY, countParameters);

        return content.flatMap(items ->
            total.map(totalElements ->
                new PageImpl<>(items, pageable, totalElements)
            )
        );
    }
}
```

In this example:

1. `findAll(...)` runs Cypher to retrieve only the page content and maps node `p` to `Person`.
2. `collectList()` collects at most `pageSize` entities, because Cypher already applies `LIMIT`.
3. `count(...)` executes a separate query, returning a `Mono<Long>`.
4. `flatMap` waits for content to finish before running count, then builds `PageImpl`.
5. `@Transactional(readOnly = true)` places both read operations in a reactive transaction if the application has configured `ReactiveNeo4jTransactionManager`.

Sequential chaining via `flatMap` avoids issuing two concurrent statements on the same reactive transaction. The method still returns `Mono<Page<Person>>`; do not call `subscribe()` or `block()` inside the service.

In this example, `Person` is a `@Node("Person")` entity with `name` and `personId` properties. The custom query must return the node `p` for SDN to map it into an entity; returning only `p.name` produces a scalar rather than a `Person`.

When calling the service, you can construct `Pageable` using `PageRequest.of(pageNumber, pageSize)`. In this example, `ORDER BY` is fixed in Cypher; `Pageable.getSort()` is not automatically injected into the query executed by `ReactiveNeo4jOperations.findAll(...)`. If dynamic sorting is required, pass valid sort choices through an allowlist and construct the `ORDER BY` clause from validated identifiers. You can pass `Sort.unsorted()` in `PageRequest` to make it clear that Cypher controls the ordering.

## 5. The count query must count the exact logical result set

The content query and the count query must represent the same result set. Conditions that alter the entity set must be kept consistent across both Cypher queries:

- Same labels and relationship patterns.
- Same `WHERE` predicates.
- Same tenant, status, access permission, or time filters.
- Same semantics for unique root nodes or result groups.

For the example finding `Person` via `ACTED_IN`, the right count query is:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
RETURN count(DISTINCT p);
```

Do not use `count(*)` when the goal is the number of unique people. `count(*)` counts intermediate rows; `count(p)` also counts non-null `p` values per row and can double-count the same node. `count(DISTINCT p)` counts each Person node once.

Suppose there are three people, where person A acted in three movies, person B acted in one movie, and person C acted in one movie. The `MATCH` produces five rows, yet there are only three people. The page content should contain three unique people and the count query must return `3`.

## 6. If a Page contains grouped DTOs, count the number of groups

Not every page represents a single root node. If a query returns one row per movie with its actor count, `Page<MovieSummary>` represents groups by `Movie`, so the count query must count unique movies.

Content query:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
WITH m, count(DISTINCT p) AS actorCount
RETURN m.movieId AS movieId,
       m.title AS title,
       m.released AS released,
       actorCount
ORDER BY released DESC, movieId ASC
SKIP $skip
LIMIT $limit;
```

Count query:

```cypher
MATCH (:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
RETURN count(DISTINCT m);
```

`count(*)` over the incoming relationships would count credits rather than unique groups/movies. For complex groups defined by multiple properties, count the unique group combinations. For example:

```cypher
CALL {
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    WHERE m.released >= $fromYear
    RETURN DISTINCT p.personId AS personId,
                    m.released AS releaseYear
}
RETURN count(*) AS totalGroups;
```

This query counts the number of distinct `(personId, releaseYear)` combinations. The subquery must accurately describe the same set of groups returned by the content query.

## 7. Combining content and count with a reactive chain

A more general pattern is assigning both publishers to variables and chaining them sequentially:

```java
Mono<List<Person>> content = neo4j
    .findAll(PAGE_QUERY, pageParameters, Person.class)
    .collectList();

Mono<Long> total = neo4j.count(COUNT_QUERY, countParameters);

return content.flatMap(items ->
    total.map(totalElements ->
        new PageImpl<>(items, pageable, totalElements)
    )
);
```

Do not use `.block()` to obtain the count result before constructing `Page`. `block()` breaks the reactive flow and can block an event-loop thread. There is also no need to call `.subscribe()` manually; the caller, WebFlux, or test will subscribe to the publisher.

You can use `Mono.zip(content, total)` if both queries are independent and not running inside the same reactive transaction. When both participate in a single transaction, sequential chaining is usually easier to control because it avoids executing two queries concurrently on the same transaction/session.

## 8. Use Slice when total count is not needed

If the UI only needs to know whether more data is available to load, there is no need to run a count query. Request `pageSize + 1` rows:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
WITH DISTINCT p
RETURN p
ORDER BY p.name ASC, p.personId ASC
SKIP $skip
LIMIT $limit;
```

Code to build `Slice<Person>`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

import reactor.core.publisher.Mono;

public Mono<Slice<Person>> findPeopleSlice(
        int fromYear,
        Pageable pageable) {

    int pageSize = pageable.getPageSize();

    Map<String, Object> parameters = Map.of(
        "fromYear", fromYear,
        "skip", pageable.getOffset(),
        "limit", pageSize + 1
    );

    return neo4j.findAll(PAGE_QUERY, parameters, Person.class)
        .collectList()
        .map(rows -> {
            boolean hasNext = rows.size() > pageSize;
            List<Person> content = hasNext
                ? new ArrayList<>(rows.subList(0, pageSize))
                : rows;

            return new SliceImpl<>(content, pageable, hasNext);
        });
}
```

If the query returns more than `pageSize` rows, the extra row is used solely to determine `hasNext`; it is excluded from content. This avoids the count query and fits "Load more" buttons or infinite scrolling.

Do not use `PageImpl` if the UI does not display the total page count. A count query can be expensive when the graph is large or predicates traverse many relationships.

## 9. Choosing Page, Slice, or Flux

| Need | Return type to consider | Database queries |
|---|---|---|
| Display total items and total pages | `Mono<Page<T>>` | One content query and one count query |
| Only need to know if a next page exists | `Mono<Slice<T>>` | One query fetching `pageSize + 1` rows |
| Stream data without page metadata | `Flux<T>` | One query with appropriate filter/limit |
| Only need a small list in a single call | `Mono<List<T>>` | One query with `LIMIT` |

Avoid defaulting to `Page` for every endpoint. If users only load chunks incrementally, `Slice` is usually sufficient and avoids count overhead.

## 10. Offset pagination and the cost of SKIP

Offset pagination uses `SKIP` to discard rows prior to the requested position. This maps easily from `Pageable.getOffset()`, yet the deeper the page, the more rows the database must process before returning content.

Example:

```cypher
MATCH (p:Person)
RETURN p
ORDER BY p.name ASC, p.personId ASC
SKIP 50000
LIMIT 20;
```

Even when returning only 20 rows, Neo4j still must identify and skip the preceding 50,000 rows in the requested order. With large offsets, query latency can grow substantially.

Offset pagination fits lists with a moderate number of pages where users need to jump directly to a specific page. For very large datasets or continuous load-more feeds, consider keyset pagination.

## 11. Keyset pagination by sort key

Keyset pagination uses the values of the last element in the previous page as a cursor. Instead of skipping N rows, the next query finds nodes that follow the cursor in the same sort order.

Example sorting by `name`, then `personId`:

```cypher
MATCH (p:Person)
WHERE $lastName IS NULL
   OR p.name > $lastName
   OR (p.name = $lastName AND p.personId > $lastPersonId)
RETURN p
ORDER BY p.name ASC, p.personId ASC
LIMIT $limit;
```

On the first page, `lastName` and `lastPersonId` are `null`. On subsequent pages, pass both values from the last node of the previous page. The cursor key must include all sort criteria to identify a unique position.

Keyset pagination has these characteristics:

- Avoids scanning and discarding all rows before an offset.
- Less sensitive to shifts caused by inserting nodes before the cursor compared to offset pagination.
- Not convenient for jumping directly to page 100.
- Typically does not provide `totalPages`; if a total count is needed, a separate count query is still required.
- If a node's sort property changes while the user pages through, the node can cross the cursor and appear twice or be skipped.

For complex or multi-column sort keys, the cursor must include every sort key value plus the unique tie-breaker key.

## 12. Ensuring count and content use the same filters

A common mistake is filtering by release year in the content query while forgetting that filter in the count query:

```cypher
// Content
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
WITH DISTINCT p
RETURN p
ORDER BY p.name, p.personId
SKIP $skip LIMIT $limit;

// Wrong: count is counting every Person with ACTED_IN.
MATCH (p:Person)-[:ACTED_IN]->(:Movie)
RETURN count(DISTINCT p);
```

The right count query must preserve the predicate:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= $fromYear
RETURN count(DISTINCT p);
```

If the content query adds access control, tenant, or status conditions, the count query must apply the exact same conditions. Otherwise, `totalElements` can be larger or smaller than the entities actually eligible for display.

Do not include page-level `SKIP`, `LIMIT`, or `ORDER BY` in the count query. Count must measure the entire logical result set before page slicing.

## 13. Count and content inside a reactive transaction

You can place a method returning `Mono<Page<T>>` inside `@Transactional(readOnly = true)` so both queries participate in a reactive transaction:

```java
@Transactional(readOnly = true)
public Mono<Page<Person>> findPeopleWithRecentCredits(
        int fromYear,
        Pageable pageable) {
    // Query content, then query count and create PageImpl.
}
```

The application must configure `ReactiveNeo4jTransactionManager`; the client/template and transaction manager must share the same Driver and database selection. The publisher must be returned to the caller so Spring manages the transaction via the Reactor context.

A transaction groups both queries into a single transactional unit, yet Neo4j's default isolation is `READ_COMMITTED`. Therefore, if another transaction writes data concurrently, the content and count queries running at slightly different times can still observe different committed states. `Page` may temporarily show a slight mismatch between content and total during concurrent writes.

If business logic requires a consistent snapshot across multiple reads, design appropriate concurrency control at the graph layer. Do not assume merely adding `@Transactional(readOnly = true)` provides snapshot isolation.

## 14. Testing with data that multiplies rows via relationships

Create a graph where one person acted in multiple movies:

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

Compare row count and unique node count:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE m.released >= 2000
RETURN count(*) AS matchedRows,
       count(p) AS personValues,
       count(DISTINCT p) AS uniquePeople;
```

Expected result:

| Metric | Result |
|---|---:|
| `matchedRows` | 5 |
| `personValues` | 5 |
| `uniquePeople` | 3 |

With `Page<Person>` of size 2:

- The first page has two unique people.
- The second page has one unique person.
- `totalElements` on both pages equals 3.
- `totalPages` equals 2.
- No person appears twice across the two pages.

With `Slice<Person>` of size 2, the query fetches up to three rows. The first page returns two people and `hasNext = true`; the second page returns one person and `hasNext = false`.

## 15. Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Using `LIMIT` without `SKIP` | Every request returns the first page | Bind offset from `Pageable.getOffset()` |
| Missing `ORDER BY` | Row order is not guaranteed | Sort explicitly before `SKIP`/`LIMIT` |
| Sorting only by a non-unique property | Rows with equal sort values can change order | Add a unique secondary tie-breaker key |
| Paginating before `DISTINCT` on the root node | A node occupies multiple slots and pages lack unique entities | `WITH DISTINCT root` before `ORDER BY`, `SKIP`, `LIMIT` |
| Using `count(*)` for an entity Page | Counts intermediate rows instead of root entities | Use `count(DISTINCT root)` |
| Count query omits predicates from the content query | `totalElements` mismatches the result set | Keep identical filter predicates in both queries |
| Count query includes `SKIP`/`LIMIT` | Total reflects only a partial page | Count the entire logical result set |
| Using `Page` when only a load-more button is needed | Runs an unnecessary count query | Use `Slice` with `pageSize + 1` |
| Calling `collectList()` before limiting in Cypher | Can load the entire graph into memory | Apply `LIMIT` in the database before collecting |
| Using very large offsets | Query must skip many rows | Consider keyset pagination |
| Calling `.block()` to build a Page | Blocks the reactive flow | Combine content and count with `flatMap`/`zip` |
| Using `Mono.zip` for multiple queries in one transaction without checking driver support | May issue concurrent queries on the same transaction/session | Chain sequentially with `flatMap` when sharing a transaction |
| Concatenating sort fields from the request into Cypher | Injection risk or syntax errors | Use an allowlist for identifiers; bind values |

## 16. Reactive pagination implementation checklist

- Determine whether the page represents root entities or grouped DTOs.
- Write the content query with `ORDER BY`, `SKIP`, and `LIMIT`.
- Add a unique secondary key to the sort order.
- If `MATCH` across relationships can multiply rows, deduplicate the root before paginating.
- Write a separate count query only when an exact total is required.
- Ensure the count query counts the exact root entities or result groups.
- Keep the exact same predicates, tenant filters, and access conditions in the count query.
- Never put offset/limit in the count query.
- Use `PageImpl` when total count is needed; use `SliceImpl` with `pageSize + 1` when only `hasNext` is needed.
- Keep data as `Flux`/`Mono` end-to-end; never call `subscribe()` or `block()` inside the service.
- If content and count share a transaction, prefer chaining queries sequentially.
- Test with a graph where one node connects to many other nodes.
- Evaluate keyset pagination if offsets grow large.
- Use `EXPLAIN` or `PROFILE` to check performance on a representative graph.

## 17. Hands-on exercises

1. Write Cypher to paginate `Person` using `SKIP` and `LIMIT`, sorted by `name` and `personId`.
2. Write a service returning `Mono<Page<Person>>` using `ReactiveNeo4jOperations.findAll(...)` and `count(...)`.
3. Create a graph where one person acted in three movies; compare `count(*)` with `count(DISTINCT p)`.
4. Remove `WITH DISTINCT p` from the content query and observe a person appearing multiple times on the page.
5. Write a count query with the same `m.released >= $fromYear` predicate as the content query.
6. Build `Slice<Person>` by querying `pageSize + 1` rows and computing `hasNext`.
7. Build `Page<MovieSummary>` with one row per movie; write a count query counting unique movies.
8. Write a keyset query by `(name, personId)` and use the last node of the previous page as the cursor.
9. Compare first-page offset latency against a large offset on a sufficiently large dataset.
10. Run content and count queries inside `@Transactional(readOnly = true)`; explain the limitation of `READ_COMMITTED` under concurrent writes.
11. Use `StepVerifier` to verify content, total, totalPages, and an empty last page.
12. Use `EXPLAIN`/`PROFILE` to inspect the impact of indexes and `ORDER BY` on pagination queries.

Upon completion, you should know how to keep content reactive, write explicit pagination Cypher, and attach a separate count query only when total metadata is required. Most importantly, the count query must count the exact logical entity set or group set represented by the page, while the content query must deduplicate graph rows before applying offset and limit.

## References

- [Spring Data Neo4j — ReactiveNeo4jOperations API 8.1.x](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jOperations.html)
- [Spring Data Neo4j — ReactiveNeo4jTemplate API 8.1.x](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jTemplate.html)
- [Spring Data Neo4j — ReactiveNeo4jRepository API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/ReactiveNeo4jRepository.html)
- [Spring Data Commons — Page and Slice query results](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Neo4j Cypher Manual — SKIP](https://neo4j.com/docs/cypher-manual/current/clauses/skip/)
- [Neo4j Cypher Manual — LIMIT](https://neo4j.com/docs/cypher-manual/current/clauses/limit/)
- [Neo4j Cypher Manual — ORDER BY](https://neo4j.com/docs/cypher-manual/current/clauses/order-by/)
