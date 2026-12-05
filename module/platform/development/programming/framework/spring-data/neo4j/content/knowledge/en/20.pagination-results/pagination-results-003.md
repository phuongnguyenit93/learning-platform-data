# Deterministic ordering and tie-breaker keys when multiple nodes share the same sort value

## Lesson objectives

When paginating results from Neo4j, choosing the right `SKIP` and `LIMIT` is not enough to guarantee consistent pages. If multiple nodes share the same sort value, the database can return them in different orders across executions when the query does not specify an additional distinguishing criterion. As a result, a node may appear on two pages or be skipped as the user moves between pages.

With Spring Data Neo4j (SDN), design a deterministic order by combining business criteria with a unique secondary key. This lesson explains why a secondary key is needed, how to apply it with derived queries and custom Cypher, how to test page boundaries, and when to switch from offset pagination to cursor (keyset) pagination.

## 1. Why is ORDER BY on a single property sometimes not enough?

Suppose an admin page displays customers ordered by newest creation timestamp. Many customers can be created within the same second, so the query sorts only by `createdAt`:

```cypher
MATCH (c:Customer)
RETURN c
ORDER BY c.createdAt DESC
SKIP 0
LIMIT 3
```

If multiple nodes share the same `createdAt`, Cypher has no criterion to decide which node comes before another within the group of equal values. Neo4j does not guarantee a deterministic order among nodes with the same sort value when the query does not specify an additional criterion.

For example, suppose five customers have the same creation timestamp:

| Customer | createdAt |
|---|---|
| C-101 | 2026-11-20T09:00:00 |
| C-102 | 2026-11-20T09:00:00 |
| C-103 | 2026-11-20T09:00:00 |
| C-104 | 2026-11-20T09:00:00 |
| C-105 | 2026-11-20T09:00:00 |

With a page size of three, a query sorted only by `createdAt` can pick any three nodes from the equal-timestamp group for the first page. When re-run to fetch the next page, the internal order of that group may differ. A node that already appeared on the first page may be pushed to a later page, or a node that never appeared may be skipped due to its shifted position.

**Deterministic ordering must establish a total order** over the result set. When values of the primary criterion are equal, a secondary criterion is needed to distinguish the nodes.

## 2. Adding a unique secondary key to ORDER BY

A common approach is to sort by the business criterion first, followed by a unique ID:

```cypher
MATCH (c:Customer)
RETURN c
ORDER BY c.createdAt DESC, c.id ASC
SKIP 0
LIMIT 3
```

This ordering has two levels:

1. `createdAt DESC`: newer customers come first.
2. `id ASC`: if two customers share the same creation timestamp, ascending ID determines the order between them.

When `id` is unique and non-null, every node has a distinct position in the result order. The same dataset and the same query conditions will produce a consistent order across reads.

In the Java model, you can declare an application-assigned ID stored as a property on the node:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String name;

    private String status;

    private LocalDateTime createdAt;

    // Constructor, getters, and setters omitted.
}
```

The example uses an application-provided ID rather than `@GeneratedValue` for the `id` field. In that case, the ID is stored as a node property and can be used as a secondary key in Cypher. The application must assign stable, non-null, unique IDs.

Create a uniqueness constraint so Neo4j enforces this rule:

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.id IS UNIQUE;
```

The constraint should be created after existing data already satisfies the uniqueness requirement. If IDs are generated via a different mechanism, choose a business property actually stored on the node and guaranteed to be unique as the secondary key.

Do not use a property that can have duplicates such as `name`, `city`, or `status` as the final criterion and assume the ordering is deterministic. The final tie-breaker key must uniquely distinguish every node in the result set.

## 3. Choosing multi-criteria ordering based on business rules

The secondary key does not have to be the second criterion. There can be multiple business criteria before the final unique key:

```cypher
MATCH (c:Customer)
WHERE c.status = $status
RETURN c
ORDER BY c.createdAt DESC,
         c.name ASC,
         c.id ASC
```

Ordering is applied sequentially:

- Newest creation timestamp first.
- If timestamps match, name in ascending order.
- If both timestamp and name match, the unique ID determines the final order.

Secondary criteria should reflect display requirements. If users expect grouping by status first, place `status` first; if newest customers are needed first, place `createdAt DESC` first. The unique key typically sits at the end of the list to break ties among remaining equal nodes.

Sort directions can differ across criteria. For example:

```cypher
ORDER BY c.status ASC, c.createdAt DESC, c.id ASC
```

Explicitly write `ASC` or `DESC` so readers understand the order. Even though Cypher has a default direction, writing it explicitly avoids misunderstandings when queries have multiple criteria.

### Null values and sort criteria

If a sort property can be `null`, determine where nodes missing values appear according to Cypher's null-sorting rules in the Neo4j version in use. Check the documentation and test with real data. If business rules require a strict order, require the primary property to be populated or normalize values before saving.

A unique secondary key only resolves cases where preceding criteria are equal. It does not replace business rules for null or malformed data.

## 4. Sorting with derived queries and Pageable

With derived queries, you can pass `Pageable` with `Sort`. Spring Data uses property names in the Java domain model to build the ordering.

Repository:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    Page<Customer> findByStatus(String status, Pageable pageable);
}
```

Creating a request for the first page with two sort criteria:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id")
        )
);

Page<Customer> page =
        customerRepository.findByStatus("ACTIVE", pageable);
```

`PageRequest.of` uses a zero-based page index. `Sort.Order.desc("createdAt")` places the newest creation timestamps first; `Sort.Order.asc("id")` breaks ties by ID.

Names in `Sort` are Java properties of the entity, not label or relationship type names. If a Java property is mapped to a different name in Neo4j via `@Property`, use the Java name in `Sort`.

When users choose a sort column in the UI, restrict choices to an API allowlist of valid properties. Never concatenate arbitrary sort strings from requests directly into Cypher. For derived queries, map valid choices to `Sort`; for custom queries, use clearly predefined query patterns for each sort option.

## 5. Writing deterministic ordering in custom Cypher

With custom queries, write the full `ORDER BY` inside the Cypher query. Example repository returning a page of customers by status:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    @Query(
        value = "MATCH (c:Customer) " +
                "WHERE c.status = $status " +
                "RETURN c " +
                "ORDER BY c.createdAt DESC, c.id ASC " +
                "SKIP $skip LIMIT $limit",
        countQuery = "MATCH (c:Customer) " +
                     "WHERE c.status = $status " +
                     "RETURN count(c)"
    )
    Page<Customer> findCustomerPageByStatus(
            @Param("status") String status,
            Pageable pageable);
}
```

Here:

- `ORDER BY c.createdAt DESC, c.id ASC` creates a total order.
- `SKIP $skip` skips the number of nodes belonging to previous pages.
- `LIMIT $limit` limits the number of nodes on the current page.
- `countQuery` counts the total matching customers to build metadata for `Page`.

When calling this custom query, pass an unsorted `Pageable` because the order is explicitly written in Cypher. SDN uses the page information to supply skip and limit values; do not assume the framework will automatically inject sorting from `Pageable` into a custom Cypher query.

Example fetching the first page:

```java
Pageable pageable = PageRequest.of(0, 20);
Page<Customer> firstPage =
        customerRepository.findCustomerPageByStatus("ACTIVE", pageable);
```

The next page uses page index 1:

```java
Pageable pageable = PageRequest.of(1, 20);
Page<Customer> secondPage =
        customerRepository.findCustomerPageByStatus("ACTIVE", pageable);
```

Both calls use the exact same `createdAt DESC, id ASC` ordering. If the filter condition includes relationship traversals that cause a root node to appear multiple times, deduplicate nodes in the data query and ensure `countQuery` counts the same unique node set. Otherwise, `Page`'s total elements may not match the actual number of entities.

### Using Slice when total element count is not needed

If the UI only needs to know whether a next page exists, you can use `Slice<Customer>`:

```java
@Query(
    "MATCH (c:Customer) " +
    "WHERE c.status = $status " +
    "RETURN c " +
    "ORDER BY c.createdAt DESC, c.id ASC " +
    "SKIP $skip LIMIT $limit"
)
Slice<Customer> findCustomerSliceByStatus(
        @Param("status") String status,
        Pageable pageable);
```

Slice does not need a count query for total elements. The ordering must still be deterministic; using Slice does not remove the need for a secondary key.

## 6. Why does the secondary key matter at page boundaries?

Suppose the page size is two and four customers share the same `createdAt`. If you sort only by timestamp, two queries can produce different orders within the equal group.

With `createdAt DESC, id ASC`, the order is clearly defined:

| Position | Customer | createdAt | id |
|---:|---|---|---|
| 1 | An | 09:00 | C-101 |
| 2 | Binh | 09:00 | C-102 |
| 3 | Chi | 09:00 | C-103 |
| 4 | Dung | 09:00 | C-104 |

With `LIMIT 2`:

- Page 0: C-101, C-102.
- Page 1 with `SKIP 2 LIMIT 2`: C-103, C-104.

Because ties within the same timestamp group are broken by ID, the two pages do not depend on the database's non-deterministic internal order.

Without a secondary key, one execution might return C-103 and C-101 on the first page, while another returns C-102 and C-103. When the application combines two pages loaded at different times, C-103 may be duplicated and C-102 missed.

The secondary key establishes a deterministic order for an unchanged dataset. However, it still does not guarantee that users traverse an immutable snapshot if the graph continues to receive writes while they flip pages.

## 7. Limitations of offset pagination when data changes

Offset pagination uses position within the sorted list:

```cypher
ORDER BY c.createdAt DESC, c.id ASC
SKIP 20
LIMIT 20
```

Suppose a user has just viewed the first page, and then a new customer is inserted at the top of the list before they request the second page. Subsequent positions shift by one. The second page may repeat the last node from the first page or miss a node.

A unique secondary key resolves non-determinism when sort values are equal, but it does not prevent positions from shifting when nodes are added, deleted, or updated between two requests.

Offset pagination remains appropriate when:

- The dataset changes infrequently while users are browsing.
- Users need to jump to an arbitrary page.
- The API needs total elements and total pages.
- The dataset is moderate in size and the cost of skipping rows is acceptable.

If data changes continuously or page depth is very high, consider keyset pagination.

## 8. Keyset pagination using sort keys as a cursor

Keyset pagination does not require the database to skip all nodes from previous pages. Instead, the application sends the values of the last node on the current page as a cursor. The next query finds nodes that come after the cursor under the same sorting rules.

With the ordering:

```cypher
ORDER BY c.createdAt DESC, c.id ASC
```

A node coming after the cursor satisfies:

- `createdAt` is less than the timestamp of the last node on the previous page; or
- `createdAt` equals that timestamp and `id` is greater than the last ID on the previous page.

Cypher for the next page:

```cypher
MATCH (c:Customer)
WHERE c.status = $status
  AND (
      c.createdAt < $lastCreatedAt
      OR (
          c.createdAt = $lastCreatedAt
          AND c.id > $lastId
      )
  )
RETURN c
ORDER BY c.createdAt DESC, c.id ASC
LIMIT $limit
```

The repository can declare:

```java
@Query(
    "MATCH (c:Customer) " +
    "WHERE c.status = $status " +
    "AND (c.createdAt < $lastCreatedAt " +
    "OR (c.createdAt = $lastCreatedAt AND c.id > $lastId)) " +
    "RETURN c " +
    "ORDER BY c.createdAt DESC, c.id ASC " +
    "LIMIT $limit"
)
List<Customer> findCustomersAfter(
        @Param("status") String status,
        @Param("lastCreatedAt") LocalDateTime lastCreatedAt,
        @Param("lastId") String lastId,
        @Param("limit") int limit);
```

The first page uses a separate query without cursor conditions. After reading a page, extract `createdAt` and `id` from the last node to use as the cursor for the next call. If you need to determine whether a next page exists, request one extra element beyond the display size and use the extra element to compute `hasNext`.

Cursor values must come from the last record of the previous page, never from an arbitrary expression taken directly from a request. Validate that `limit` is positive and ensure the cursor contains both components.

Keyset pagination requires sort criteria that are stable, comparable, and non-null within the query scope. If the sort order or direction changes, the cursor comparison condition must change accordingly. The example above is valid for `createdAt DESC, id ASC`; you cannot copy that exact predicate for `createdAt ASC, id DESC`.

Keyset reduces deep-offset costs and mitigates position shifts caused by new records inserted before the cursor. However, it does not create an absolute snapshot: if an existing node's `createdAt` changes and crosses the cursor, that node can still be duplicated or skipped. Therefore, prefer immutable sort keys such as an unchanging creation timestamp and a stable ID.

## 9. Choosing a pagination strategy

| Criterion | Offset with Page | Offset with Slice | Keyset/Cursor |
|---|---|---|---|
| Deterministic ordering | Requires ORDER BY and secondary key | Requires ORDER BY and secondary key | Requires matching ordering and cursor |
| Total element count | Yes | No | Usually no |
| Jump to arbitrary page | Yes | Yes | Not convenient |
| Very deep pages | Can be costly due to SKIP | Can be costly due to SKIP | Usually more efficient |
| New data inserted before current position | Can shift offsets | Can shift offsets | Less impact on already-passed cursor |
| Sort data modified | Can duplicate or skip | Can duplicate or skip | Can duplicate or skip if crossing cursor |
| Best suited for | Admin tables, search with total pages | Simple feeds needing to know if more data exists | Large feeds, infinite scroll, data with frequent inserts |

Choose a strategy based on the user experience and how data changes. If you need to display "page 4 of 12", Page is convenient. If the UI only has a "Load more" button, Slice or cursor may fit better. If you need efficiency on large datasets with sequential browsing, keyset is worth considering.

Whichever strategy you choose, define the ordering at the query layer and test it on data with many duplicate sort values.

## 10. Testing ordering and pagination

A test that only creates data with distinct sort values is insufficient to catch a missing secondary key bug. Create fixtures containing multiple nodes with identical values on the primary criterion, especially across the boundary between two pages.

For example, with a page size of two, create at least five customers with the same `createdAt` but different IDs. Then read consecutive pages and verify:

1. Each page does not exceed the requested size.
2. Ordering within each page follows `createdAt DESC, id ASC`.
3. The next page starts after the last node of the previous page according to the chosen order.
4. When data is unchanged, merging pages produces no duplicate IDs.
5. No matching node is omitted.
6. `Page.getTotalElements()` matches the number of unique nodes satisfying the condition.

Example integration test skeleton:

```java
@DataNeo4jTest
class CustomerPaginationTest {

    @Autowired
    private CustomerRepository customerRepository;

    @Test
    void shouldKeepStableOrderWhenCreatedAtValuesAreEqual() {
        // Create five Customers with the same createdAt and distinct IDs.
        // Persist data through the repository.
        // Read Page 0 and Page 1 with Sort:
        // createdAt DESC, id ASC.
        // Assert exact ID ordering and no duplicate IDs across the two pages.
    }
}
```

For keyset pagination, verify that the cursor is built from the last node on the page and the next query returns nodes following that node. Add tests when two or more nodes share the same `createdAt`, since that is where the cursor predicate relies on the secondary key.

Also add a separate test simulating a new node inserted before the cursor or a node whose sort key changes between two reads. This test confirms the consistency behavior promised by the API while demonstrating pagination limits under concurrent changes.

## 11. Optimizing queries while preserving correct ordering

Deterministic ordering is a correctness requirement for results; indexes are performance optimization tools. Do not remove `ORDER BY` just because the current query happens to return rows in the desired order from an index.

Several principles:

- Filter on high-selectivity properties before sorting the result set.
- Create appropriate indexes for frequent filter conditions, then use `PROFILE` to inspect the execution plan.
- Return only the nodes or projections needed by the screen.
- For deep offsets, evaluate keyset pagination instead of increasing `SKIP` unboundedly.
- Keep the secondary key a suitable size and data type with unique values.
- Avoid changing sort criteria across pages of the same browsing session.

An index can help Neo4j find or sort data more efficiently in certain plans, but it does not itself define the result ordering contract. That contract still lives in Cypher's `ORDER BY` or a valid derived query `Sort`.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sorting only by `createdAt` with many equal values | Order among equal nodes is undefined | Add a unique secondary key such as `id` |
| Using `name` as the secondary key even though names can duplicate | Some nodes still lack a distinguishing order | Add a unique ID as the final criterion |
| Using different sort orders on the first and subsequent pages | Nodes are duplicated or skipped | Use the exact same ordering across all calls |
| Assuming `Pageable` automatically adds sorting to custom Cypher | Query may run in its written order or not as the UI expects | Write `ORDER BY` explicitly in custom queries |
| Using a mutable property as the secondary key | Nodes can change positions across reads | Prefer a stable ID and immutable sort key |
| Using large `SKIP` for a continuous data feed | Higher cost and offset drift when data changes | Consider keyset pagination |
| Switching to keyset while keeping the old predicate after reversing sort direction | Can skip results or return wrong order | Derive the cursor predicate from the exact sort order |
| Failing to create a constraint for the secondary key | Duplicate IDs break total ordering | Create a uniqueness constraint and validate data |
| Assuming a secondary key solves all concurrent modifications | Inserts, deletes, or updates can still alter the result set | Define consistency policy and use an appropriate snapshot/cursor |

## 13. Self-check

1. Why is `ORDER BY c.createdAt DESC` insufficient when many nodes share the same timestamp?
2. What characteristics should a secondary key have to establish a total order?
3. In `ORDER BY c.createdAt DESC, c.id ASC`, which criterion is evaluated first?
4. Why must the same sort order be used for all pages?
5. Does a unique secondary key prevent offset drift when a new node is inserted?
6. What information does keyset pagination use to determine the next page?
7. With `createdAt DESC, id ASC`, how is the "after last node" cursor condition written?
8. When should you choose Page, Slice, or keyset pagination?
9. Why is it important to test data with many duplicate sort values?

Create five customers with the same `createdAt` and different IDs. Query with `ORDER BY createdAt DESC` and paginate to observe the results. Then add `id ASC`, re-read all pages, and verify there are no duplicate or missing IDs when data is unchanged. Finally, insert a new node at the top of the list between two requests, compare offset pagination with keyset pagination, and record the limitations of each approach.

## References

- [Neo4j Cypher Manual — ORDER BY](https://neo4j.com/docs/cypher-manual/current/clauses/order-by/)
- [Spring Data Commons — Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html)
- [Spring Data Neo4j — Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
