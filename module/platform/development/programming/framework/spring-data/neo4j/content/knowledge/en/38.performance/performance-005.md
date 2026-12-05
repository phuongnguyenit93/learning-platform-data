# Paginating Root Entities and Avoiding Result Multiplication from Relationships

When paginating a list of entities that have multiple relationships, paginate the root nodes first and then load the related nodes and relationships. If you place `SKIP` and `LIMIT` after a `MATCH` that expands a collection relationship, Cypher paginates result rows rather than root entities. A person with multiple orders may appear multiple times on a single page, while that person's relationships get split across different pages.

Spring Data Neo4j (SDN) maps custom query results record by record. Each root entity needs sufficient graph data inside one record for SDN to assemble associations properly. Therefore, when a query yields multiple rows for the same root node, collect relationships and related nodes with `collect()` or an aggregating subquery before returning.

In the `SPRING_DATA_NEO4J` module, this technique enables repositories to return `Page<Person>` or `Slice<Person>` with accurate root entity counts, fully hydrated relationships, and queries that scale as the graph grows. This lesson also explains how to write `countQuery`, pick deterministic sorting, avoid Cartesian products, and consider keyset pagination when offsets get deep.

## 1. Why Does Paginating After MATCHing Relationships Break?

Suppose the domain has `Person` and `Order`. One person can place multiple orders:

```cypher
CREATE (p1:Person {id: 'P-01'}),
       (p2:Person {id: 'P-02'}),
       (o1:Order {id: 'O-01'}),
       (o2:Order {id: 'O-02'}),
       (o3:Order {id: 'O-03'}),
       (o4:Order {id: 'O-04'}),
       (o5:Order {id: 'O-05'}),
       (o6:Order {id: 'O-06'});

MATCH (p1:Person {id: 'P-01'}), (p2:Person {id: 'P-02'}),
      (o1:Order {id: 'O-01'}), (o2:Order {id: 'O-02'}),
      (o3:Order {id: 'O-03'}), (o4:Order {id: 'O-04'}),
      (o5:Order {id: 'O-05'}), (o6:Order {id: 'O-06'})
CREATE (p1)-[:PLACED]->(o1),
       (p1)-[:PLACED]->(o2),
       (p1)-[:PLACED]->(o3),
       (p1)-[:PLACED]->(o4),
       (p1)-[:PLACED]->(o5),
       (p2)-[:PLACED]->(o6);
```

Naive query:

```cypher
MATCH (p:Person)-[r:PLACED]->(o:Order)
RETURN p, r, o
ORDER BY p.name
SKIP $skip
LIMIT $limit;
```

If `P-01` has five orders, the intermediate result has five rows for the same `Person`. With `LIMIT 3`, the first page can contain three rows for `P-01`, even though the application expects three distinct people. The next page could start with the remaining two orders of `P-01` before moving on to `P-02`.

```mermaid
flowchart TD
    A[Person P-01] --> B1[Order O-01]
    A --> B2[Order O-02]
    A --> B3[Order O-03]
    A --> B4[Order O-04]
    A --> B5[Order O-05]
    C[Person P-02] --> D[Order O-06]
    E[MATCH produces 6 rows] --> F[SKIP / LIMIT on rows]
    F --> G[Page can contain P-01 multiple times]
```

This is a record-level issue, not a bug in `Pageable`. Neo4j returns one record per matching relationship/node pair. SDN receives multiple records containing the same root node, so results can duplicate entities or hydrate only part of an association depending on query structure. SDN documentation recommends that custom queries do not construct result sets with multiple records for the same root node.

## 2. Distinguishing Root Entity, Record, and Relationship

When paginating, define clearly which unit the API is meant to return:

| Concept | Example | Meaning |
|---|---|---|
| Root entity | One `Person` | The unit counted as one item in a page |
| Cypher record | One `p, r, o` row | One row in the query's result set |
| Relationship | One `PLACED` edge | Can cause one root entity to generate multiple records |
| Related node | One `Order` | Data to collect alongside the relationship to hydrate the association |

If an API returns a list of people, `pageSize = 20` must mean at most 20 `Person` items, not 20 relationships or 20 joined rows. `totalElements` must also count matching `Person` nodes, not orders.

`RETURN DISTINCT p` is not a complete fix for the query above. It removes duplicate root-node rows, but returning only `p` leaves out the relationships and related nodes needed by SDN for hydration. Returning `DISTINCT p, r, o` still emits a separate record for each distinct relationship. Relationship data must be collected into collections.

## 3. Illustrative Entity Model

The example uses `String` business IDs to keep Cypher queries readable. Unrelated accessors and constructors are omitted:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;
    private boolean active;
    private Instant createdAt;

    @Relationship(type = "PLACED", direction = Relationship.Direction.OUTGOING)
    private List<Order> orders;
}
```

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Order")
public class Order {

    @Id
    private String id;

    private String status;
}
```

`Person.orders` is a collection relationship. When reading a `Person`, SDN needs the `Person` node, `PLACED` relationships, and related `Order` nodes to build the `orders` list.

## 4. The Right Rule: Paginate Roots First, Expand the Graph After

First locate and sort only the root nodes. Next apply `SKIP`/`LIMIT`. Once the page of root nodes is selected, fetch related relationships and child nodes and gather them into collections:

```cypher
MATCH (p:Person)
WHERE p.active = $active
WITH p
ORDER BY p.createdAt DESC, p.id ASC
SKIP $skip
LIMIT $limit
CALL {
    WITH p
    OPTIONAL MATCH (p)-[r:PLACED]->(o:Order)
    RETURN collect(r) AS placedRelationships,
           collect(o) AS orders
}
RETURN p, placedRelationships, orders
ORDER BY p.createdAt DESC, p.id ASC;
```

The query executes in order:

1. `MATCH (p:Person)` locates root nodes.
2. `WHERE` filters by `Person` properties.
3. `WITH p` passes the root node set to the next stage.
4. `ORDER BY`, `SKIP`, `LIMIT` select the exact page of `Person` nodes.
5. `CALL { ... }` expands each `Person` on the page and collects relationships and `Order` nodes.
6. `RETURN` emits one record per `Person`, containing the root node and related collections.

`OPTIONAL MATCH` preserves people who have no orders yet. When no relationships match, `collect()` returns an empty collection rather than dropping the root node. If business logic only wants people who already have orders, apply that filter at the root stage before paginating.

Crucially, `SKIP` and `LIMIT` must appear before collection expansion. Moving them to the end of the query brings back relationship-level pagination bugs.

## 5. Filtering Root Entities by Relationship Criteria Without Row Multiplication

Sometimes a list of people is filtered by order status—for instance, selecting only people with at least one `PAID` order. Written directly:

```cypher
MATCH (p:Person)-[:PLACED]->(o:Order)
WHERE o.status = $status
RETURN p;
```

a person with multiple `PAID` orders still produces multiple rows. You could add `WITH DISTINCT p`, but for existence checks an `EXISTS` subquery expresses intent more cleanly and avoids expanding the root set into multiple rows:

```cypher
MATCH (p:Person)
WHERE p.active = $active
  AND EXISTS {
      MATCH (p)-[:PLACED]->(o:Order)
      WHERE o.status = $status
  }
WITH p
ORDER BY p.createdAt DESC, p.id ASC
SKIP $skip
LIMIT $limit
CALL {
    WITH p
    OPTIONAL MATCH (p)-[r:PLACED]->(o:Order)
    WHERE o.status = $status
    RETURN collect(r) AS placedRelationships,
           collect(o) AS orders
}
RETURN p, placedRelationships, orders
ORDER BY p.createdAt DESC, p.id ASC;
```

`EXISTS` only checks whether at least one matching order exists, without emitting extra records per order. Once the page of people is chosen, the subquery loads matching orders to hydrate the collection. If you want to show all orders for the selected people, drop the `o.status` filter inside the subquery while keeping `EXISTS` in the root phase.

For more complex relationship filters, express the condition via `EXISTS` or a subquery returning a single summary value per root node. Only use a direct expanding `MATCH` if you aggregate back to one record per root before paginating.

## 6. Calling Custom Queries Through a Repository with Slice

SDN supports `Pageable`, `Slice`, and `Page` on query methods. For a custom query returning `Slice<T>`, the Cypher itself must use both `$skip` and `$limit` parameters. `Slice` tells whether a next page exists without requiring the total element count.

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)
        WHERE p.active = $active
        WITH p
        ORDER BY p.createdAt DESC, p.id ASC
        SKIP $skip LIMIT $limit
        CALL {
            WITH p
            OPTIONAL MATCH (p)-[r:PLACED]->(o:Order)
            RETURN collect(r) AS placedRelationships,
                   collect(o) AS orders
        }
        RETURN p, placedRelationships, orders
        ORDER BY p.createdAt DESC, p.id ASC
        """)
    Slice<Person> findActivePeople(
        @Param("active") boolean active,
        Pageable pageable
    );
}
```

When invoking a custom `Slice` query, pass an unsorted `Pageable` because ordering is explicitly declared in Cypher:

```java
Pageable pageable = PageRequest.of(0, 20);
Slice<Person> firstSlice = personRepository.findActivePeople(true, pageable);

boolean hasMore = firstSlice.hasNext();
```

Important notes:

- The query must include both `$skip` and `$limit`; otherwise SDN warns and pagination will not work as expected.
- Custom queries must define deterministic ordering. Here `createdAt DESC, id ASC` uses ID as a tie-breaker when multiple people share a creation timestamp.
- SDN does not automatically inject sorting from `Pageable` into this custom query. Leave `Pageable` unsorted or explicitly use SDN's `orderBy` support if dynamic sorting is genuinely needed.
- `Slice` does not provide `totalElements` or `totalPages`; it only indicates whether more data can be fetched.

## 7. Using Page When You Need the Total Root Entity Count

`Page<T>` carries metadata for total elements and total pages. Consequently, SDN must execute an additional count query. With custom queries, declare `countQuery` and make sure it counts root entities using the exact same filter conditions.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query(
        value = """
            MATCH (p:Person)
            WHERE p.active = $active
              AND EXISTS {
                  MATCH (p)-[:PLACED]->(o:Order)
                  WHERE o.status = $status
              }
            WITH p
            ORDER BY p.createdAt DESC, p.id ASC
            SKIP $skip LIMIT $limit
            CALL {
                WITH p
                OPTIONAL MATCH (p)-[r:PLACED]->(o:Order)
                WHERE o.status = $status
                RETURN collect(r) AS placedRelationships,
                       collect(o) AS orders
            }
            RETURN p, placedRelationships, orders
            ORDER BY p.createdAt DESC, p.id ASC
            """,
        countQuery = """
            MATCH (p:Person)
            WHERE p.active = $active
              AND EXISTS {
                  MATCH (p)-[:PLACED]->(o:Order)
                  WHERE o.status = $status
              }
            RETURN count(p)
            """
    )
    Page<Person> findPeopleWithOrdersInStatus(
        @Param("active") boolean active,
        @Param("status") String status,
        Pageable pageable
    );
}
```

The count query does not need to fetch `Order` or `PLACED` because they are only used for the existence condition. Each `Person` produces only one row in the count query, so `count(p)` equals the exact total number of matching root entities.

Like custom `Slice`, custom `Page` queries also need explicit `SKIP`/`LIMIT` and deterministic ordering. Because Cypher already declares `ORDER BY`, pass an unsorted `Pageable`; `countQuery` executes separately to populate total-element metadata.

If a count query must `MATCH` across a collection relationship, count distinct root nodes:

```cypher
MATCH (p:Person)-[:PLACED]->(o:Order)
WHERE o.status = $status
RETURN count(DISTINCT p);
```

Do not use `count(*)` or `count(o)` if the API needs the total number of people. Those expressions count rows or orders rather than root entities. The count query must preserve the exact filtering logic of the content query; if the two queries differ, `totalElements` will not match the actual data.

## 8. When to Use a Derived Finder Instead of @Query?

If filtering relies solely on properties of the root entity, a derived finder is usually more concise and SDN handles `Pageable` automatically:

```java
Page<Person> findByActiveTrue(Pageable pageable);
```

This is a good fit when you do not need custom Cypher control or custom graph hydration. If you only need to know whether another page exists, you can use `Slice<Person>` as the return type for the corresponding finder; declare one of the two return types per method. Use custom `@Query` when you need to:

- Filter root nodes using complex relationship conditions.
- Choose specific relationships/nodes to hydrate.
- Use `EXISTS`, subqueries, or specialized aggregations.
- Explicitly control sorting, root pagination, and count queries.

With custom queries, SDN assumes the returned shape is tailored to map the domain model. Avoid returning a partially hydrated entity and then passing that same object into a write operation, as relationships omitted from the query may be treated as nonexistent during persistence.

## 9. Avoiding Cartesian Products with Multiple Collection Relationships

A root node may have multiple collection types, such as a `Person` with `PLACED` orders and `REVIEWED` books. Expanding both branches in the same query:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[orderRel:PLACED]->(o:Order)
OPTIONAL MATCH (p)-[reviewRel:REVIEWED]->(b:Book)
RETURN p, orderRel, o, reviewRel, b;
```

a person with 4 orders and 3 reviewed books produces up to 12 rows from the Cartesian product of the two branches. If collected directly, each order and review can appear repeated multiple times in the collections.

Aggregate each branch independently using correlated subqueries:

```cypher
MATCH (p:Person)
WHERE p.active = $active
WITH p
ORDER BY p.createdAt DESC, p.id ASC
SKIP $skip LIMIT $limit
CALL {
    WITH p
    OPTIONAL MATCH (p)-[orderRel:PLACED]->(o:Order)
    RETURN collect(orderRel) AS orderRelationships,
           collect(o) AS orders
}
CALL {
    WITH p
    OPTIONAL MATCH (p)-[reviewRel:REVIEWED]->(b:Book)
    RETURN collect(reviewRel) AS reviewRelationships,
           collect(b) AS reviewedBooks
}
RETURN p,
       orderRelationships,
       orders,
       reviewRelationships,
       reviewedBooks
ORDER BY p.createdAt DESC, p.id ASC;
```

Each subquery returns one aggregated record per `Person`; the branches do not multiply each other's rows. SDN receives a single record holding the root and each relationship/node collection, allowing it to hydrate the respective associations.

`collect(DISTINCT value)` can help if a single branch produces duplicates on its own, but it should not be used to mask a structurally flawed query. Identify why relationships repeat and prefer splitting independent aggregations into separate branches. `DISTINCT` on relationships preserves distinct relationships, yet cannot undo pagination that already occurred over multiplied rows earlier.

## 10. Bounding the Size of the Hydrated Graph

Paginating root entities only limits the number of people per page. It does not limit how many relationships each person has. If a `Person` has hundreds of thousands of orders, `collect()`ing all orders still builds a massive record even when the page size is 10.

Select data based on what the screen or use case requires:

- If the screen only needs order counts, return `count(o)` as a DTO rather than hydrating every `Order`.
- If only the most recent few orders are needed, use a subquery with `ORDER BY` and `LIMIT` per root.
- If a full order list is needed, paginate `Order` in a dedicated endpoint or repository.
- If a full graph is needed for a domain operation, load it in that specific use case instead of a general list query.

Example returning order count per person:

```cypher
MATCH (p:Person)
WHERE p.active = $active
WITH p
ORDER BY p.createdAt DESC, p.id ASC
SKIP $skip LIMIT $limit
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:PLACED]->(o:Order)
    RETURN count(o) AS orderCount
}
RETURN p.id AS personId,
       p.name AS name,
       orderCount
ORDER BY p.createdAt DESC, p.id ASC;
```

This output fits a DTO/read model, not a full `Person` entity. If you want SDN to hydrate relationship collections, return the root node together with the corresponding relationships and nodes as shown earlier.

## 11. Deterministic Ordering and Offset Pagination

A paginated query needs deterministic ordering. If you only specify `ORDER BY p.createdAt DESC` and multiple people share the same timestamp, their relative order is not guaranteed. Moving from page to page, a node may shift positions and appear twice or be skipped.

Add a unique key as a tie-breaker:

```cypher
ORDER BY p.createdAt DESC, p.id ASC
```

If `id` is a unique business property of `Person`, it establishes a stable total order. Ensure a uniqueness constraint exists on that property when uniqueness is required by the domain.

Offset pagination with `SKIP`/`LIMIT` integrates cleanly with `Pageable`, though larger offsets force Neo4j to traverse and discard more rows before returning a page. For very deep pages or rapidly changing data, consider keyset pagination.

### Cursor-Based Keyset Pagination

With `createdAt DESC, id ASC` ordering, the cursor stores the timestamp and ID of the last element from the previous page. The next page fetches only nodes after that cursor:

```cypher
MATCH (p:Person)
WHERE p.active = $active
  AND (
      p.createdAt < $lastCreatedAt
      OR (p.createdAt = $lastCreatedAt AND p.id > $lastId)
  )
WITH p
ORDER BY p.createdAt DESC, p.id ASC
LIMIT $limit
CALL {
    WITH p
    OPTIONAL MATCH (p)-[r:PLACED]->(o:Order)
    RETURN collect(r) AS placedRelationships,
           collect(o) AS orders
}
RETURN p, placedRelationships, orders
ORDER BY p.createdAt DESC, p.id ASC;
```

The first page has no cursor, so use a separate query or a carefully designed optional cursor condition. Keyset pagination avoids `SKIP` and is typically steadier and faster on large datasets. In return, the API normally returns a `Slice`/cursor rather than absolute page numbers; the client must send back the cursor from the previous page's final item.

Keyset pagination also does not create an immutable snapshot across requests. If sorted data is modified while a user pages through, record positions can still shift. Use stable, immutable sort fields where possible and clarify whether mid-pagination edits are acceptable in the business flow.

## 12. Indexes and Measuring Performance

Root-first pagination fixes result distortion, yet the query still needs to locate and sort root nodes efficiently. Create indexes tailored to your filter predicates and sort order.

Example index for `active` and `createdAt`:

```cypher
CREATE RANGE INDEX person_active_created_idx IF NOT EXISTS
FOR (p:Person)
ON (p.active, p.createdAt);
```

If `id` is a business key, create a separate uniqueness constraint:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;
```

Composite indexes can support queries with equality predicates followed by sorting/ranges on matching properties. Actual effectiveness depends on property order in the index, predicate types, cardinality, and Neo4j version. Do not create an index merely because a property appears in `ORDER BY`; verify with the query plan.

Inspect queries with `EXPLAIN` to view the execution plan and `PROFILE` in an appropriate environment to observe actual rows, DB hits, and operators. Verify:

- Root nodes are located using appropriate indexes/constraints.
- `SKIP`/`LIMIT` are applied before expanding collections.
- No operators multiply rows via Cartesian products.
- Final record count equals the number of root entities on the page.
- Subqueries load only required relationships.
- The count query does not scan unnecessary relationships or mistakenly count child nodes.

Do not benchmark queries solely on tiny graphs. Use datasets with realistic fan-out distributions, including roots with very many relationships and roots with none.

## 13. Testing Pagination Correctness

A useful test should construct data with uneven relationship counts, such as:

- `P-01` has 5 orders.
- `P-02` has 1 order.
- `P-03` has 0 orders.
- `P-04` has 3 orders.

With page size 2, verify:

1. Each page contains at most two distinct `Person` entities.
2. No `Person` repeats across pages when data is unchanged.
3. `totalElements` equals the number of matching `Person` entities, not total orders.
4. A `Person` with many orders still receives all needed relationships/nodes hydrated on its page.
5. A `Person` with no orders still appears when using `OPTIONAL MATCH` and permitted by business rules.
6. Relationships are not duplicated by a Cartesian product across two independent collections.
7. Page ordering remains stable when multiple `Person` nodes share `createdAt`.

Example repository assertion:

```java
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable firstPageRequest = PageRequest.of(0, 2);
Pageable secondPageRequest = PageRequest.of(1, 2);

Page<Person> firstPage = repository.findPeopleWithOrdersInStatus(
    true, "PAID", firstPageRequest
);
Page<Person> secondPage = repository.findPeopleWithOrdersInStatus(
    true, "PAID", secondPageRequest
);

assertThat(firstPage.getContent()).hasSizeLessThanOrEqualTo(2);
assertThat(firstPage.getTotalElements()).isEqualTo(expectedPeopleCount);

Set<String> firstIds = firstPage.getContent().stream()
    .map(Person::getId)
    .collect(Collectors.toSet());
Set<String> secondIds = secondPage.getContent().stream()
    .map(Person::getId)
    .collect(Collectors.toSet());

assertThat(firstIds).doesNotContainAnyElementsOf(secondIds);
```

This snippet illustrates a test with a fixed database fixture; add your project's imports and data setup. If data is updated between two page requests, offset pagination can shift results; cross-page uniqueness tests should run against an unchanged dataset.

## 14. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Same `Person` appears multiple times on one page | `SKIP`/`LIMIT` runs after `MATCH`ing a collection relationship | Paginate root nodes before expanding relationships |
| A person's relationships split across two pages | Each relationship emits a separate record prior to pagination | Use `collect()` to emit one record per root |
| `totalElements` exceeds actual people count | Count query counts joined rows or child nodes | Count `count(p)` when one row per root or `count(DISTINCT p)` |
| Root nodes with no relationships disappear | Mandatory `MATCH` used on collection | Use `OPTIONAL MATCH` if roots without children should remain |
| Relationships repeat in collections | Multiple collections expanded in one query causing a Cartesian product | Split branches with correlated subqueries and aggregate separately |
| `Page` reports wrong total count | `countQuery` filters differ from the content query | Synchronize predicates and count root entities |
| Custom `Slice` does not paginate | Query missing `$skip` or `$limit` | Include both parameters in Cypher |
| Page order shifts between calls | `ORDER BY` lacks a unique tie-breaker | Append a stable ID to the sort order |
| Deep pages get progressively slower | Large offsets with `SKIP` | Consider keyset pagination |
| Query returns entities with empty associations | Only root node returned or insufficient relationships/nodes returned | Return root along with `collect(relationship)` and `collect(node)` |
| Hydrating one page still consumes high memory | Roots have huge child counts and `collect()` loads all | Return projections/DTOs or paginate children separately |
| Data lost after write following custom query | Partially hydrated entity passed to save | Never pass partial read models as write models; load full graph or use DTOs |

## 15. Self-Check

1. Why does `MATCH (p)-[r]->(o) ... SKIP ... LIMIT ...` paginate rows instead of `Person` entities?
2. Why does SDN recommend one record per root node in custom queries?
3. What problem does `RETURN DISTINCT p` solve, and what does it still lack for relationship hydration?
4. How do `collect(r)` and `collect(o)` help SDN assemble associations?
5. Why filter roots with `EXISTS` when the condition only requires at least one matching relationship?
6. Which pagination parameters does a custom `Slice` query require?
7. Why does a custom `Page` query need `countQuery`, and why must it count root entities?
8. How does a Cartesian product occur when one root has two collection relationships?
9. How do correlated subqueries avoid multiplying rows across collections?
10. Why is a unique tie-breaker needed in `ORDER BY`?
11. When should you switch from offset pagination to keyset pagination?
12. Why can a small page size still produce huge results if each root has too many relationships?

Correct pagination in SDN begins by treating the root entity as the unit of a page. Filter and sort root nodes, apply `SKIP`/`LIMIT`, and only then expand the graph and collect relationships/nodes into one record per root. Use `countQuery` to count roots accurately, `EXISTS` to filter by relationships without multiplying rows, separate subqueries per collection, and deterministic tie-breakers in sorting. For large datasets or deep pages, consider keyset pagination and hydrate only the relationships the use case truly requires.

## References

- [Spring Data Neo4j 8.2 — Custom queries and relationship mapping](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — FAQ: Pages and Slices in custom queries](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Defining query methods and pagination](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Neo4j Cypher Manual — WITH clause](https://neo4j.com/docs/cypher-manual/current/clauses/with/)
- [Neo4j Cypher Manual — CALL subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/call-subquery/)
- [Neo4j Cypher Manual — EXISTS subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/existential/)
