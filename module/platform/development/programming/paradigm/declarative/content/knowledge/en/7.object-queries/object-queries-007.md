# Projection, Pagination, and Result Contracts

Object-oriented queries typically operate on entities, attributes, and relationships in the domain model. When an application needs to read data, the questions are not only "which objects should be fetched?" but also "which fields should be returned?", "how should results be divided into pages?", and "what guarantees can callers rely on?".

**Projection** defines the shape of selected data. **Pagination** bounds and organizes the result set into consumable chunks. **The result contract** specifies the content, ordering, metadata, missing values, and stability that the calling layer can expect. These three decisions must be designed together because they affect performance, semantics, and API evolvability.

In the Java Persistence API (JPA), JPQL and the Criteria API describe queries over the entity model: entity names, attributes, and object relationships. Spring Data JPA adds return types such as entities, interface projections, DTOs, `Page`, and `Slice`. This article uses those technologies as examples to explain how to construct well-shaped results and semantically sound pagination.

## 1. Object Queries and Result Shape

In SQL, queries typically name physical tables and columns. In JPQL, queries typically name entities and attributes of the object model. For example, `Order` is an entity, `customer` is a relationship, and `createdAt` is a Java attribute; they do not necessarily match database table or column names.

~~~jpql
SELECT o
FROM Order o
WHERE o.status = :status
ORDER BY o.createdAt DESC
~~~

The query above returns `Order` objects satisfying the condition. The author specifies the desired set of entities; the provider translates the query to SQL and selects an execution approach suited to the mapping, dialect, and DBMS.

However, a list screen might only need order ID, customer name, total amount, and creation timestamp. Loading the full `Order` entity along with its associations can read more columns than needed, trigger lazy loading, or place managed objects into the persistence context even though the application only formats data for display.

Projection solves result-shape selection directly in the query. Instead of returning full entities, the query can return a subset of fields or a dedicated read DTO.

## 2. What Is a Projection?

A projection is the selection of a subset of data from query results to produce a specific output shape. It answers the question: **what data does the caller need to see for this task?**

Suppose the `Order` entity has many attributes: shipping address, internal notes, payment details, line-item list, and status timestamps. An order list table needs only:

- Order ID.
- Customer name.
- Total amount.
- Creation timestamp.
- Order status.

Projection lets the query fetch exactly those fields. The result is leaner, easier to control, and decouples the presentation layer from storage structure.

### 2.1. Returning Entities

~~~java
List<Order> findByStatus(OrderStatus status);
~~~

Returning entities is appropriate when business logic needs to work with managed objects, update attributes, and persist changes inside a transaction. Entities can participate in dirty checking, lazy/eager relationships, and the persistence context lifecycle.

However, entities are usually poor return contracts for APIs or read screens. They may contain internal fields, cyclic relationships, lazy attributes, or structures that evolve with domain design. Serializing entities directly can also trigger extra queries and cause errors once the persistence context closes.

### 2.2. Interface Projections

Spring Data JPA supports getter-based interface projections:

~~~java
public interface OrderSummaryView {
    Long getId();
    String getCustomerName();
    BigDecimal getTotal();
    Instant getCreatedAt();
}
~~~

A query can select values with matching aliases:

~~~java
@Query("""
    SELECT
        o.id AS id,
        c.name AS customerName,
        o.total AS total,
        o.createdAt AS createdAt
    FROM Order o
    JOIN o.customer c
    WHERE o.status = :status
    """)
List<OrderSummaryView> findSummaries(OrderStatus status);
~~~

Aliases must match the property names expected by the projection. Interface projections allow concise read-contract declarations, especially with Spring Data repositories.

Nested projections can be convenient when a slice of a relationship is needed, yet do not assume they always select only a few columns. Depending on projection structure and implementation, association paths can generate joins or load extra related structures. Inspect the generated SQL and measure actual query counts.

### 2.3. DTO Projections via Constructor Expressions

A DTO is a data type designed to transfer results. In JPQL, constructor expressions can instantiate DTOs directly:

~~~java
public record OrderSummary(
    Long id,
    String customerName,
    BigDecimal total,
    Instant createdAt
) {}
~~~

~~~java
@Query("""
    SELECT new com.example.read.OrderSummary(
        o.id,
        c.name,
        o.total,
        o.createdAt
    )
    FROM Order o
    JOIN o.customer c
    WHERE o.status = :status
    """)
List<OrderSummary> findSummaries(OrderStatus status);
~~~

JPQL requires the fully qualified class name in constructor expressions. The DTO type must have a constructor matching the order and types of selected expressions. Java records can be used when supported by the Java version and project setup.

DTO projections decouple the returned data shape from entities. They suit lists, reports, read APIs, and aggregate queries. DTOs are instantiated to carry data; they do not become managed entities in the persistence context.

### 2.4. Choosing a Projection by Purpose

| Form | When Appropriate | Considerations |
|---|---|---|
| Entity | Domain operations, updates, and dirty checking are needed | May load excess data, lazy associations, and persistence state |
| Interface projection | A small, simple set of getters is needed | Aliases, nested projections, and generated SQL must be checked |
| DTO/class/record projection | A clear, stable read contract is needed | Constructor and data types must match the query |
| Scalar projection | One or a few values like count, sum, or identifiers are needed | Callers must know the exact meaning of each value |
| Tuple/map projection | Flexible results or dynamic queries are needed | Less type-safe than DTOs and easily tied to alias names |

No single projection type fits all queries. Choose based on caller needs, data lifecycle, and execution cost.

## 3. Projection as a Result Contract

A projection is not merely column optimization. It defines the data the calling layer is permitted to depend on.

For example, `OrderSummary` can commit to:

- `id` is the order identifier.
- `customerName` is the customer's name at query time.
- `total` is the total amount according to the system's pricing rules.
- `createdAt` is the creation timestamp following the application's time-zone convention.

If the caller needs only the display name, do not force it to understand the entire `Customer` entity. If internal fields are added to the entity later, the `OrderSummary` contract can remain unchanged.

### 3.1. Do Not Return Entities Just to Read a Few Fields

When returning entities for read lists, an application can encounter:

- Unused columns being loaded.
- Lazy associations accessed in loops, causing N+1 queries.
- Serialization accidentally walking deep or cyclic relationships.
- Entity refactorings breaking APIs.
- The persistence context holding more objects than needed.

DTO projections clarify what data is returned and reduce coupling to the entity graph. Still, projections do not automatically make queries fast: joins, filter predicates, indexes, and row counts determine cost. Measure the actual SQL.

### 3.2. NULL Values and Missing Relationships

If a query uses `LEFT JOIN` to keep `Order` even without a `Customer`, the `customerName` field in the DTO may be `NULL`:

~~~jpql
SELECT new com.example.read.OrderSummary(
    o.id, c.name, o.total, o.createdAt
)
FROM Order o
LEFT JOIN o.customer c
WHERE o.status = :status
~~~

The DTO and API must define whether that field can be absent. If business rules guarantee a name always exists, an `INNER JOIN` or proper data constraints may be appropriate. If customers can be soft-deleted or unlinked, represent the missing state explicitly.

`COALESCE` can provide a default value:

~~~jpql
SELECT COALESCE(c.name, 'Unknown customer')
FROM Order o
LEFT JOIN o.customer c
~~~

Use defaults only when they carry accurate business meaning. Replacing `NULL` with an empty string can erase the distinction between "no data" and "data present with empty content".

### 3.3. Projections with Aggregates

Projections can also return aggregated results instead of individual entities:

~~~java
public record CustomerSpend(
    Long customerId,
    BigDecimal totalSpent,
    Long orderCount
) {}
~~~

~~~jpql
SELECT new com.example.read.CustomerSpend(
    c.id,
    SUM(o.total),
    COUNT(o)
)
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
GROUP BY c.id
HAVING SUM(o.total) >= :minimum
~~~

Here, each result represents a customer and aggregated figures. The contract must specify the scope of included orders, handling of customers with zero orders, and aggregate return types. To retain customers without orders, consider `LEFT JOIN` and how `SUM`/`COUNT` behave on empty groups.

### 3.4. Projections Do Not Replace Authorization Rules

A DTO omitting sensitive fields reduces accidental exposure via serialization, but it does not enforce access control. Tenant conditions, ownership checks, and access policies must still be enforced inside the query or an appropriate security layer.

For instance, querying by order ID should be scoped to the caller's tenant or permissions. Do not fetch a broad DTO and rely on the UI layer to hide unauthorized fields or rows. Authorization checks belong at a trusted boundary.

## 4. What Is Pagination and Why Need a Clear Contract?

Pagination splits a large result set into smaller chunks. It bounds data transfer, reduces memory usage, and helps UIs or APIs consume results incrementally.

A pagination contract must define:

- Maximum and default page size.
- Page numbering convention or cursor construction.
- Result ordering.
- Whether metadata includes total record counts.
- Behavior when a page is empty or the page index is out of bounds.
- How newly inserted or deleted records affect subsequent pages.

Without a stable sort order, "page 2" has no reliable meaning. A query lacking `ORDER BY` can return rows in different orders across runs even when underlying data has not changed.

## 5. Offset Pagination

Offset pagination skips a number of rows and fetches a subsequent batch. In Spring Data, `Pageable` can be used:

~~~java
Pageable pageable = PageRequest.of(
    pageNumber,
    pageSize,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<OrderSummary> result =
    repository.findSummaries(status, pageable);
~~~

Semantically, the query sorts rows, skips rows from prior pages, and returns the next `pageSize` rows. The provider translates this into the DBMS's pagination mechanism, typically `LIMIT/OFFSET` or equivalent syntax.

### 5.1. Always Provide Deterministic Ordering

Sorting solely by `createdAt` may be insufficient because multiple orders can share the exact same timestamp. Adding `id` as a tie-breaker establishes a stable total order:

~~~jpql
ORDER BY o.createdAt DESC, o.id DESC
~~~

If two rows share identical sort keys, the DBMS is free to return them in arbitrary order. A unique key as tie-breaker fixes each row's position.

Ordering must be applied consistently across all pages. Never fetch page 1 ordered by `createdAt` and page 2 ordered by `id`, or implicitly change sort order between calls.

### 5.2. Advantages and Limits of Offset Pagination

Offset pagination works well when:

- Users need to jump to arbitrary page numbers.
- Datasets are moderate in size.
- Queries have indexes supporting filtering and sorting.
- The system tolerates position shifts when underlying data changes.

Large offsets can be costly because the DBMS still has to locate and skip many rows before the target window. If a user pages deep into a massive table, cost can grow with page depth.

Furthermore, offset pagination does not automatically create a snapshot. Suppose page 1 returns items A through J. Before fetching page 2, a new item is inserted at the top of the list. With the same offset, a previously seen item can reappear on the next page; conversely, an item can be skipped if a record ahead of the current offset is deleted.

### 5.3. Page, Slice, and List in Spring Data

Spring Data JPA offers several common return types:

| Return Type | Contents | Cost/Meaning |
|---|---|---|
| `Page<T>` | Page content plus total elements and total pages | Usually requires an extra count query to compute totals |
| `Slice<T>` | Page content and whether a next page exists | Typically fetches one extra row to determine `hasNext`, avoiding a full count |
| `List<T>` with `Pageable` | Content bounded by pagination request | No full `Page`/`Slice` metadata |
| Unpaginated `List<T>` | Full result set | Risk of loading large data volumes |

Use `Page` when the UI genuinely needs total result counts or total page counts. Use `Slice` when only knowing whether more data remains is needed. If computing total counts is expensive or unnecessary, avoid requesting a count just to render a "Load more" button.

### 5.4. Count Queries Must Count the Right Result Unit

When using `Page`, Spring Data may derive a count query or use an explicitly declared one. In a one-to-many join query, a derived count may count joined rows instead of the logical entities or DTOs seen by the user.

For instance, if an order has many lines, joining `Order` with `OrderItem` produces multiple intermediate rows per `Order`. The count must count distinct orders:

~~~jpql
SELECT COUNT(DISTINCT o.id)
FROM Order o
JOIN o.items i
WHERE i.product.id = :productId
~~~

For aggregate DTO queries with `GROUP BY` or `HAVING`, the count query may need to count the number of groups under the same conditions. Do not assume the root table's row count equals the projection's item count.

When queries are complex, declaring an explicit `countQuery` gives control over semantics and avoids framework misinference or inefficient SQL. The count query must apply the exact same filter and authorization scope as the content query.

## 6. Keyset Pagination (Seek Pagination)

Keyset pagination uses values from the last row of the current page as an anchor to locate the next page. Instead of skipping a large number of rows, the query asks for rows following the cursor in the defined sort order.

Suppose newest orders come first by `(createdAt, id)`. After returning a page, the cursor stores `createdAt` and `id` of the last row. The next page uses the condition:

~~~jpql
SELECT new com.example.read.OrderSummary(
    o.id, c.name, o.total, o.createdAt
)
FROM Order o
JOIN o.customer c
WHERE o.status = :status
  AND (
      o.createdAt < :cursorCreatedAt
      OR (
          o.createdAt = :cursorCreatedAt
          AND o.id < :cursorId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
~~~

The application fetches up to `pageSize + 1` rows. If an extra row exists, a next page is available; return `pageSize` rows and construct a cursor from the last returned row. This is a common pattern, though exact predicates must match sort directions and DBMS capabilities.

### 6.1. Cursors Must Include All Sort Keys

If ordering is `createdAt DESC, id DESC`, the cursor must contain both values. Storing only `createdAt` is insufficient when multiple rows share the same timestamp. If additional sort criteria exist, the cursor must carry whatever values uniquely identify the position.

Cursor fields should remain stable during traversal. If a sort field is mutated after the previous page was read, a row can cross the cursor boundary. For historical feeds, prefer immutable time keys or define clear behavior when data mutates.

### 6.2. Advantages and Limits

Keyset pagination typically suits:

- Event streams, transaction histories, and large lists.
- Sequential loading in chronological or monotonic key order.
- Cases requiring stable performance on deep pages.
- "Next page" style APIs rather than jumping to arbitrary page numbers.

It is inconvenient for jumping straight to page 50 because there is no positional offset. Nor do users automatically get total page counts unless the system runs a separate count query.

### 6.3. Indexes Should Match Predicates and Ordering

If a query filters by `status` and sorts by `createdAt, id`, a composite index can help:

~~~sql
CREATE INDEX idx_orders_status_created_id
ON orders (status, created_at DESC, id DESC);
~~~

This is a physical SQL example; exact syntax and directional index utilization depend on the DBMS. Inspect execution plans and measure on realistic data. Overly wide indexes also increase write overhead and storage size.

## 7. Avoiding Pagination Bugs When Joining Many-Valued Associations

A classic ORM pitfall is paginating entities while fetch-joining a collection.

Suppose each `Order` has multiple `OrderItem`s. The query:

~~~jpql
SELECT DISTINCT o
FROM Order o
LEFT JOIN FETCH o.items
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
~~~

can produce multiple SQL rows for the same `Order` because each line item adds a joined row. Applying a page limit to those SQL rows could slice right through the middle of an order's items.

JPA does not define portable pagination semantics when combining result limits with collection fetch joins. Depending on the provider, it may load all rows and paginate in memory, emit warnings, or behave unpredictably. Check provider documentation and actual SQL; never assume `DISTINCT` solves this issue.

### 7.1. Two-Step Approach

A common pattern is paginating entity IDs first and then loading related data for those IDs:

Step one, fetch the page of IDs:

~~~jpql
SELECT o.id
FROM Order o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
~~~

Step two, fetch the required entities or projections:

~~~jpql
SELECT DISTINCT o
FROM Order o
LEFT JOIN FETCH o.items
WHERE o.id IN :ids
~~~

Step two may not preserve the order of the ID list. If the contract requires the original ordering, re-sort by the fetched ID list or reapply the sort criteria. Both steps should execute within a transaction with appropriate consistency if data might change in between.

For read lists, a DTO projection can be better than fetching an entire collection. Aggregates or item counts can be queried separately, avoiding loading the full entity graph.

### 7.2. Batch Fetching and EntityGraph

Batch fetching reduces query counts when loading associations in groups. `EntityGraph` specifies which associations to fetch for a query. These are data-loading controls, not projection contracts.

Even when combining `EntityGraph` or batch fetching with pagination, verify whether collections are joined into multiple rows and how the provider enforces limits. No annotation automatically guarantees every form of pagination is efficient.

## 8. Pagination Contracts for APIs

A paginated API must define its response structure clearly. For `Page`, a structure might look like:

~~~json
{
  "items": [
    {
      "id": 981,
      "customerName": "Nguyen An",
      "total": 1250000,
      "createdAt": "2026-10-12T08:30:00Z"
    }
  ],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 145,
    "totalPages": 8,
    "hasNext": true
  },
  "sort": [
    "createdAt,DESC",
    "id,DESC"
  ]
}
~~~

The contract should clarify:

- Whether page numbers are 0-based or 1-based.
- Default size and maximum size.
- Whether `totalElements` reflects a specific snapshot or a query-time count.
- Whether an out-of-range page returns an empty list or an error.
- Default sort and tie-breaker ordering.
- Nullable fields and timestamp formatting.
- Which filter conditions remain consistent across pages.

Never leave API consumers guessing whether page numbers start at 0 or 1, or whether an empty page means end-of-data or invalid parameters.

### 8.1. Cursor APIs Have Different Contracts

With keyset pagination, the response might contain:

~~~json
{
  "items": [
    {
      "id": 981,
      "customerName": "Nguyen An",
      "total": 1250000,
      "createdAt": "2026-10-12T08:30:00Z"
    }
  ],
  "nextCursor": "eyJjcmVhdGVkQXQiOi..."
}
~~~

Cursors should be treated as opaque tokens: clients send them back verbatim without interpreting or editing internal values. The server should validate that the cursor matches the requested query type, filters, and sort order. If a cursor contains sensitive data or could be tampered with to alter a query, sign or encrypt it according to security requirements.

Cursors do not replace access checks. Even with signed cursors, the server must enforce tenant scope and authorization on every request. The token only resumes reading position; it grants no data-access rights.

### 8.2. Filters and Sorting Are Part of the Contract

If users can filter by status, date, or customer, every page must use the exact same filters. If filters change between page 1 and page 2, the result is no longer a consistent traversal of a dataset.

Never concatenate arbitrary column names from requests into queries. Bind filter values as parameters; map sort field names through an allowlist of supported attributes. This controls query surface area and keeps API behavior deterministic.

### 8.3. Counts and Content May Observe Different Points in Time

`Page` typically requires a content query and a count query. If data changes between those two queries, `totalElements` may not strictly match the returned rows. Consistency depends on transaction isolation and the DBMS.

The contract must state the required accuracy level. Reports requiring a consistent snapshot may need an appropriate transaction isolation level or data snapshot. Continuously updating feeds may treat total counts as approximate.

## 9. Result Contracts and Evolvability

Projections decouple read contracts from the entity model, yet contracts still need API governance.

### 9.1. Field Names and Semantics Must Be Stable

A `total` field must define whether it is pre-tax, post-tax, net of refunds, or just the sum of order lines. A `createdAt` field must specify time zone and format. Changing a field's meaning while keeping its name and type can still break clients.

DTOs should reflect use-case or API terminology rather than copying internal entity attribute names blindly. Internal mappings can evolve while keeping the DTO unchanged as long as external semantics remain intact.

### 9.2. Adding, Removing, and Modifying Fields

Adding a nullable field is typically easier to keep backward compatible than changing an existing field's type or meaning. Removing fields, renaming, changing nullability, or altering sort order can impact clients.

If an API needs to evolve independently, version endpoints or response schemas. Do not expose raw entity serialization as a shared contract, because any domain refactor can accidentally become a breaking API change.

### 9.3. Contracts Must Clarify Duplicate Data

A one-to-many join can return multiple rows for the same parent entity. A DTO projection can contain multiple records with the same ID if the query selects at the child-row level. Authors must define the unit (grain) of one item in the result: an order, an order line, or an aggregated group.

`DISTINCT` can deduplicate rows across selected columns, but it does not automatically establish the right business grain. If every element represents one `Order`, design both query and count at the `Order` level; if every element represents an `OrderItem`, make the contract explicit about it.

## 10. Testing Projections and Pagination

Tests must verify both content and pagination mechanics, not merely that queries execute without errors.

### 10.1. Testing Projections

- Only contracted fields appear in the DTO.
- Interface projection aliases match getters.
- Constructor expressions match parameter types and order.
- `NULL` values are represented accurately.
- `LEFT JOIN` and `INNER JOIN` retain or exclude rows per business rules.
- Aggregates, `GROUP BY`, and `HAVING` produce one item per grain.
- No unexpected N+1 queries occur.
- Sensitive data does not appear in projections.

### 10.2. Testing Offset Pagination

With data sharing identical timestamps, verify the tie-breaker produces deterministic order. Check:

- First page has the requested size.
- Last page has the expected remainder count.
- Out-of-bounds pages follow defined behavior.
- Pages neither duplicate nor skip items when data is unchanged.
- Count query counts the exact result unit.
- Filters, sort, and tenant scope apply identically to content and count queries.

Also test inserting/deleting records between page fetches to observe and document behavior under concurrent updates.

### 10.3. Testing Keyset Pagination

- Cursor includes all sort keys.
- Rows with equal sort keys are traversed accurately via secondary keys.
- The last item of the previous page does not reappear on the next page.
- No rows are skipped in a stable dataset.
- Malformed, expired, or filter-mismatched cursors are handled cleanly.
- Access permissions and tenant scoping apply on every continuation request.

### 10.4. Verifying Performance via Actual SQL

Enable SQL logging or use JPA provider observability tools to confirm:

- Projections actually select fewer columns than entity queries.
- No N+1 queries happen when reading association attributes.
- Whether `Page` triggers a count query and whether its cost is acceptable.
- Collection joins do not cause row multiplication or in-memory pagination.
- Indexes support both filtering and ordering.
- Deep offsets do not inflate cost excessively.

Then examine DBMS execution plans on representative data. Do not infer performance purely from JPQL line count or DTO field count.

## 11. Workflow for Designing a Paginated Object Query

1. **Determine the result unit (grain).** Is one element an entity, an entity-level DTO, a detail line, or an aggregate group?
2. **Design the projection.** Select only fields required by the use case; clarify nullability and semantics for every value.
3. **Identify required joins.** Choose `INNER`/`LEFT JOIN` per row-retention rules and avoid loading unnecessary graphs.
4. **Establish a total ordering.** Choose sort fields and add a unique key as tie-breaker.
5. **Choose a pagination mechanism.** Use `Page` when totals are needed, `Slice` when only `hasNext` is needed, offset for jumping pages, and keyset for sequential traversal of large sets.
6. **Design count or cursor.** Ensure counts match the grain; ensure cursors carry all sort keys and tie to matching filters.
7. **Define the response contract.** Specify metadata, nullability, timestamps, sorting, empty pages, and page-size caps.
8. **Test correctness and performance.** Verify results, counts, ordering, mutating data, generated SQL, and actual execution cost.

| Decision | Question to Answer | Consequence If Overlooked |
|---|---|---|
| Projection | Which fields does the caller actually need? | Over-fetching, data leaks, or entity coupling |
| Grain | What unit does each item represent? | Duplicate rows, wrong counts, wrong aggregates |
| Join | Keep objects without child rows? | Dropped rows or multiplied rows |
| Sort | Is ordering uniquely determined? | Duplicated or skipped items across pages |
| Pagination | Are total page counts needed or just "load more"? | Expensive count queries or missing metadata |
| Fetch strategy | Is a collection joined in a paginated query? | Multiplied rows or in-memory pagination |
| Contract | Which fields and metadata may clients rely on? | Internal changes break APIs |
| Consistency | How are data changes between pages handled? | Users observe inconsistent results |

## 12. Key Principles to Remember

Projection defines the shape of returned data; pagination defines how result sets are split; the contract defines what callers can rely upon. Choose DTO or interface projections for read use cases with clear shapes, use entities when lifecycle and domain behavior are required, and never let serialization determine public data graphs.

Offset suits numbered pages on moderate datasets with stable ordering. Keyset suits sequential traversal of large sets using cursors containing all sort keys. `Page`, `Slice`, and `List` represent distinct metadata levels; count queries must count the exact result unit. When joining collections, exercise extra care with pagination and inspect provider behavior.

**A well-designed object query returns the exact shape callers need, partitions results in an explainable order, and publishes a contract clear enough for long-term client use.**
