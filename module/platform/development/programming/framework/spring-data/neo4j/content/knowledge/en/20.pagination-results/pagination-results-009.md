# Keyset pagination with custom Cypher for large datasets

When a Neo4j query returns tens of thousands or millions of nodes, paginating with `SKIP` and `LIMIT` can become expensive on deep pages. Neo4j still has to locate and skip rows preceding the requested position. For large datasets, a suitable alternative is keyset pagination, also known as seek pagination: instead of sending the number of rows to skip, the client sends the values of the last record from the previous page so the query resumes from that position.

In Spring Data Neo4j (SDN), this can be implemented with custom Cypher via `@Query`, returning a lightweight projection, and encoding the last page's keys into a cursor for the next call. This approach is especially useful for feeds, event lists, transaction histories, or infinite scroll screens.

## 1. Why is keyset pagination suited for large datasets?

Offset pagination typically looks like:

~~~cypher
MATCH (person:Person {status: $status})
RETURN person
ORDER BY person.createdAt, person.id
SKIP $offset
LIMIT $limit
~~~

`SKIP` requires the query to discard an initial number of rows. As the offset grows large, the database still has to process the data preceding the requested page. Beyond that cost, data inserted or deleted between two calls can shift row positions: users may see duplicate or skipped records while paging.

Keyset pagination uses the sort values of the last received record:

~~~cypher
MATCH (person:Person {status: $status})
WHERE person.createdAt > $afterCreatedAt
   OR (person.createdAt = $afterCreatedAt AND person.id > $afterId)
RETURN person
ORDER BY person.createdAt ASC, person.id ASC
LIMIT $limit
~~~

The `WHERE` condition tells the database to find only records after the cursor. The query does not need to count or skip all preceding rows. With suitable indexes and a good execution plan, this approach generally maintains more stable performance as users traverse deeply through many pages.

## 2. Choosing deterministic sort keys

Keyset pagination is only correct when result ordering is deterministic. If sorting only by `createdAt`, multiple nodes can share the same creation timestamp. In that case, the cursor cannot pinpoint the exact position among nodes with identical values.

Add a unique key as a secondary criterion, such as a business ID:

~~~cypher
ORDER BY person.createdAt ASC, person.id ASC
~~~

The position of each row is the key tuple `(createdAt, id)`. The next-page predicate must compare from left to right:

~~~cypher
person.createdAt > $afterCreatedAt
OR (person.createdAt = $afterCreatedAt AND person.id > $afterId)
~~~

This is a lexicographic comparison: a record comes after if its creation timestamp is greater, or if timestamps are equal and its ID is greater. The ID must be unique within the result set and both keys must have stable values.

Guidelines for choosing cursor keys:

- Sort keys must be populated on every node in the result set; avoid `null` or complex null rules.
- The final key should be unique, such as an ID backed by a uniqueness constraint.
- Prefer fields that remain immutable throughout pagination, such as creation timestamp and ID.
- Use the exact same `ORDER BY` expression and cursor predicate across every page.
- If sorting by multiple fields, build the comparison condition matching each equal prefix before comparing the next field.

If users select descending order, flip both the ordering and the comparison operators. For example:

~~~cypher
WHERE person.createdAt < $afterCreatedAt
   OR (person.createdAt = $afterCreatedAt AND person.id < $afterId)
RETURN person.id AS id, person.name AS name, person.createdAt AS createdAt
ORDER BY person.createdAt DESC, person.id DESC
LIMIT $limit
~~~

Never change `ORDER BY` while keeping the `>` operator from an ascending query; doing so will cause the cursor to move in the wrong direction or repeat results.

## 3. Preparing data and indexes

The example uses `Person` nodes with properties `id`, `status`, `name`, and `createdAt`. The `createdAt` timestamp is stored as a Neo4j `LOCAL DATETIME`, corresponding to `java.time.LocalDateTime` in the Java example.

Sample data can be created with `localdatetime()` to ensure the proper temporal type:

~~~cypher
CREATE (person:Person {
    id: $personId,
    status: $status,
    name: $name,
    createdAt: localdatetime()
})
~~~

In real applications, set `createdAt` once when creating the node and do not modify it during normal updates.

The identifier should be protected by a uniqueness constraint:

~~~cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE person.id IS UNIQUE
~~~

You can create a composite index for the filter condition and primary sort field:

~~~cypher
CREATE INDEX person_status_created_at IF NOT EXISTS
FOR (person:Person)
ON (person.status, person.createdAt)
~~~

An index helps Neo4j locate nodes by `status` and predicates on `createdAt` more efficiently in many cases. Whether the index can satisfy the full `createdAt, id` ordering depends on the Neo4j version, index structure, and execution plan. Verify with `EXPLAIN` and `PROFILE` on production-like data sizes; do not assume merely creating an index guarantees an optimal query.

Nodes missing `createdAt` are excluded by the sample query. If that represents valid domain data, define explicit sorting rules or populate the value before including them in the paginated set.

## 4. Creating a projection for a result row

There is no need to load the full entity graph if the list only requires a few fields. Declare a row projection:

~~~java
import java.time.LocalDateTime;

public interface PersonCursorRow {
    String getId();
    String getName();
    LocalDateTime getCreatedAt();
}
~~~

The projection includes `createdAt` and `id` because the service needs both values to build the cursor. Users may only see `name`, but the cursor must retain all sort keys.

## 5. Writing queries for the first page and next pages

The first page has no cursor. Separating the first-page query from the next-page query avoids an `OR $cursor IS NULL` condition on every call and keeps the seek logic clear.

The repository can declare two methods:

~~~java
import java.time.LocalDateTime;
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person {status: $status})
        WHERE person.createdAt IS NOT NULL
          AND person.id IS NOT NULL
        RETURN person.id AS id,
               person.name AS name,
               person.createdAt AS createdAt
        ORDER BY person.createdAt ASC, person.id ASC
        LIMIT $limit
        """)
    List<PersonCursorRow> findFirstPage(
        @Param("status") String status,
        @Param("limit") int limit
    );

    @Query("""
        MATCH (person:Person {status: $status})
        WHERE person.createdAt IS NOT NULL
          AND person.id IS NOT NULL
          AND (person.createdAt > $afterCreatedAt
               OR (person.createdAt = $afterCreatedAt AND person.id > $afterId))
        RETURN person.id AS id,
               person.name AS name,
               person.createdAt AS createdAt
        ORDER BY person.createdAt ASC, person.id ASC
        LIMIT $limit
        """)
    List<PersonCursorRow> findNextPage(
        @Param("status") String status,
        @Param("afterCreatedAt") LocalDateTime afterCreatedAt,
        @Param("afterId") String afterId,
        @Param("limit") int limit
    );
}
~~~

Both queries return aliases `id`, `name`, and `createdAt` matching the getters on `PersonCursorRow`. The first page sorts by the two keys; the next page uses those same two keys to determine the starting position.

Keeping `WHERE` and `ORDER BY` consistent is mandatory. If the first page uses one filter while the next page uses another, or if the cursor is generated under a different order, pagination results will lose continuity.

## 6. Fetching one extra row to detect the next page

Keyset pagination typically does not need a `COUNT(*)` query just to know whether a next page exists. Request `pageSize + 1` rows:

- If the number of returned rows does not exceed `pageSize`, this is the last page.
- If `pageSize + 1` rows are returned, at least one next row exists.
- Return only the first `pageSize` rows to the client.
- The next cursor must be taken from the last row actually returned to the client, not from the extra lookahead row.

Service example:

~~~java
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public record PersonCursor(LocalDateTime createdAt, String id) {}

public interface PersonCursorCodec {
    String encode(LocalDateTime createdAt, String id, String status);
    PersonCursor decode(String token, String expectedStatus);
}

PersonCursor cursor = cursorToken == null
    ? null
    : cursorCodec.decode(cursorToken, status);
int pageSize = validatePageSize(requestedPageSize);
int fetchSize = pageSize + 1;

List<PersonCursorRow> fetched = cursor == null
    ? personRepository.findFirstPage(status, fetchSize)
    : personRepository.findNextPage(
        status, cursor.createdAt(), cursor.id(), fetchSize
    );

boolean hasNext = fetched.size() > pageSize;
List<PersonCursorRow> items = hasNext
    ? new ArrayList<>(fetched.subList(0, pageSize))
    : fetched;

String nextCursor = null;
if (hasNext && !items.isEmpty()) {
    PersonCursorRow lastItem = items.get(items.size() - 1);
    nextCursor = cursorCodec.encode(lastItem.getCreatedAt(), lastItem.getId(), status);
}
~~~

This illustrates the flow in the service; `PersonCursorCodec` and `validatePageSize` are application-defined components, not built-in SDN APIs. The codec should verify that the cursor belongs to the matching `status` filter before returning the seek keys. `validatePageSize` should reject non-positive values and cap the maximum size per API policy.

If you use the extra lookahead row as the cursor, that row will be skipped on the next page because the next query searches strictly after the cursor. Therefore, the cursor must be built from the last row actually sent to the client.

## 7. Designing cursors for an API

A cursor must contain enough keys to resume the query. For this example, the logical payload might be:

~~~json
{
  "createdAt": "2026-11-26T09:30:00",
  "id": "person-204"
}
~~~

APIs commonly encode the payload into an opaque string, such as URL-safe Base64. Base64 is only an encoding; it does not protect integrity or hide data. If clients must not alter cursor keys, sign the payload with a MAC or use an appropriate authenticated token mechanism.

Cursors should be bound to the filter conditions and sort order. For example, a cursor created for `status = ACTIVE` should not be reused with `status = INACTIVE`. You can include filter values, sort version, and page size in the payload or validate them alongside the cursor on the server.

When decoding a cursor, validate structure, data types, length limits, and format version. Never treat a cursor as proof of authorization; every request must still be authenticated and checked for data access permissions.

The response can use a generic DTO:

~~~java
import java.util.List;

public record CursorPage<T>(
    List<T> items,
    String nextCursor,
    boolean hasNext
) {}
~~~

The last page returns `hasNext = false` and `nextCursor = null`. Keyset APIs usually do not provide total pages or total record counts because counting can be expensive and is unnecessary for infinite-scroll experiences.

## 8. Handling data changes between calls

Keyset pagination avoids shifting rows before the cursor due to inserts/deletes as happens in offset pagination, but it does not automatically create a consistent snapshot across multiple requests.

For example:

- A new node inserted with a sort key greater than the current cursor may appear on a subsequent page.
- A node already displayed that is deleted before the next call will no longer appear.
- If `createdAt` or a sort key is modified, a node can move from before the cursor to after the cursor or vice versa, causing duplication or omission.

To mitigate this, prefer immutable sort keys. For feeds that need to bound data at the starting point, you can capture a watermark on the first page—such as a starting timestamp or maximum ID value—and apply that same watermark condition to every page. A watermark excludes records newer than that threshold, though it does not create an absolute snapshot if older records can be inserted late or if filter/sort properties are updated.

If business requirements demand an absolute consistent snapshot across multiple pages, design a dedicated snapshot/versioning mechanism; do not assume multiple HTTP requests will automatically share the same Neo4j transaction.

## 9. Filters and dynamic ordering

Filter values such as `status`, cursor timestamps, and IDs should be passed as Cypher parameters. Never concatenate client-supplied strings directly into queries.

Property names and sort directions cannot be safely substituted using ordinary parameter values inside `ORDER BY`. If an API supports multiple sort options, allowlist valid choices and use a dedicated query/method for each ordering, ensuring every option has a cursor predicate matching its sort direction.

For multi-field ordering such as `createdAt ASC, priority DESC, id ASC`, the predicate must express the exact mixed lexicographic comparison: first field greater, or first field equal and second field smaller, or first two fields equal and ID greater. Never apply a single comparison operator across all fields.

## 10. Optimizing and verifying queries

For keyset pagination to perform well on large datasets:

1. Start from selective node labels and equality filters.
2. Create indexes suited to filter properties and primary sort keys.
3. Keep cursors compact, containing only necessary scalar values.
4. Return only the columns needed by the screen and the cursor.
5. Cap page size to avoid loading too many nodes at once.
6. Use `EXPLAIN` to inspect the plan and `PROFILE` to measure DB hits, row counts, and actual operators.
7. Benchmark both the first page and deep pages using production-like data distributions.

If a node has many relationships and the query needs to filter across them, check the cardinality of each branch. Avoid generating many intermediate rows only to apply `DISTINCT` if you can filter early or use `EXISTS`/subqueries appropriately. Keyset only optimizes page positioning; it does not automatically make an expensive graph pattern cheap.

## 11. Keyset vs. offset: choosing by need

| Criterion | Offset (`SKIP`/`LIMIT`) | Keyset (cursor) |
| --- | --- | --- |
| Jump to arbitrary page number | Convenient | Requires cursor from prior position |
| Deep pages on large sets | Skip cost can grow | Seeks from cursor keys; usually more stable with proper indexes |
| Data changes between calls | Prone to row position shifts | Less affected by changes before cursor, though not a snapshot |
| Display total page count | Usually paired with count query | Usually does not require count |
| Backward navigation | Easy to compute offset | Requires reverse cursor and query ordering |

Offset fits small tables or UIs that need direct jumps to specific pages. Keyset fits large datasets, sequential access, and infinite scroll. You can combine both strategies across different screens in the same application.

## 12. Self-check exercises

1. Why can a large `SKIP` make queries expensive on large datasets?
2. Why is sorting only by `createdAt` insufficient for a deterministic cursor?
3. Given the ordering `createdAt ASC, id ASC`, write the `WHERE` predicate for the next page.
4. Why should the service fetch `pageSize + 1` rows and build the cursor from the last row returned to the client?
5. Besides sort keys, what information should a cursor carry and validate?
6. Does keyset pagination guarantee an absolute snapshot when nodes are updated between calls?
7. What should you verify with `EXPLAIN` and `PROFILE` after creating indexes?

Upon completing this lesson, you should be able to design a deterministic cursor from multiple sort keys, write first-page and next-page Cypher queries, integrate them with SDN repositories/services, and understand the limitations when the graph changes between calls. This forms the foundation for efficient pagination on large Neo4j datasets.
