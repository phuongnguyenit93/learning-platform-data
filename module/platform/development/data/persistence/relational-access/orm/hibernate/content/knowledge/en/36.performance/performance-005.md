# Paginating Correctly with To-Many Relationships and Stable Ordering

Pagination often looks simple: sort a list, then take `LIMIT` rows with `OFFSET`. However, when Hibernate must load a root entity along with a **to-many** relationship such as `@OneToMany` or `@ManyToMany`, a page of “10 orders” no longer corresponds to 10 SQL rows.

An order can have 0, 1, or 20 line items. When `JOIN FETCH`ing a collection, the database returns multiple rows for the same order. Applying a SQL limit directly on the join result can cut a page mid-collection, miss root entities, or yield unstable results. Hibernate may have to fall back to in-memory pagination to preserve entity semantics, which can end up reading a very large volume of data.

A separate issue is **unstable ordering**. `ORDER BY created_at` is insufficient if multiple records share the same timestamp. As pages are read, records can repeat or be skipped if the sort does not form a total order. Adding a unique key as a tie-breaker, or using keyset pagination with a cursor containing all sort keys, defines clear page boundaries.

This lesson explains how to paginate root entities with collections in Hibernate/JPA, how to avoid row multiplication, the two-query strategy of fetching IDs and then fetching the graph, accurate count queries, sorting by child attributes, keyset pagination, consistency under concurrent data changes, fetch strategy selection, and testing against a real database.

---

## 1. First Define What “One Row on the Page” Means

Consider the model:

```text
PurchaseOrder
  id
  orderNumber
  createdAt
  status
  |
  +-- lines: List<OrderLine>
          id
          sku
          quantity
```

Screen requirement:

> Display the 20 newest orders, each with all of its line items.

The unit of pagination is **PurchaseOrder**, not `OrderLine`, and not a row of the SQL join result.

If you query:

```sql
SELECT o.*, l.*
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
ORDER BY o.created_at DESC;
```

the database may return:

| order_id | created_at | line_id | sku |
| --- | --- | --- | --- |
| 105 | 10:00 | 1 | A |
| 105 | 10:00 | 2 | B |
| 105 | 10:00 | 3 | C |
| 104 | 09:59 | 4 | D |
| 103 | 09:58 | NULL | NULL |

There are 5 SQL rows yet only 3 root orders. Adding `LIMIT 2` makes the database return only the first two rows of Order#105. A page would contain one order with a truncated collection if the ORM interpreted the result directly.

**Pagination must limit root IDs first, and only then load collections**, or use another query shape that guarantees the database limits root entities before expanding collections.

## 2. Why Does Collection `JOIN FETCH` Multiply Row Counts?

JPQL:

```java
select o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
```

`JOIN FETCH` tells Hibernate to load the collection in the same query. In SQL, each root-child pair produces one row.

If a root has 5 children, root columns repeat 5 times. If a root has no children, `LEFT JOIN` produces one row with null child columns.

Approximate SQL row count:

\[
\text{rows} \approx \sum_{o \in roots} \max(1, |children(o)|)
\]

This is why `setMaxResults(20)` on a query fetching a collection does not naturally mean “20 roots”.

### 2.1. Example of a Page Cut Mid-Collection

Suppose the SQL is:

```sql
SELECT o.id, o.created_at, l.id, l.sku
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
ORDER BY o.created_at DESC
LIMIT 3 OFFSET 0;
```

Result:

```text
Order#105 + Line#1
Order#105 + Line#2
Order#105 + Line#3
```

The page has 3 SQL rows yet only 1 order. If the limit cuts after Line#2, the ORM cannot treat that as the complete collection of Order#105.

With a collection fetch join, Hibernate may log a warning and apply pagination in memory so it does not return semantically truncated collections. The application can then load many or all joined rows before selecting the page of root entities.

**Do not rely on Hibernate “handling it automatically” as a performance solution.** Design the query to limit roots before fetching collections.

## 3. Hibernate May Paginate in Memory

A query such as:

```java
List<PurchaseOrder> page = em.createQuery("""
    select o
    from PurchaseOrder o
    left join fetch o.lines
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

can cause Hibernate to:
1. Execute the fetch-join SQL without the expected SQL-level limit.
2. Read all matching rows.
3. Deduplicate root entities and hydrate collections.
4. Apply offset/limit in memory.

Consequence: a 20-order page can still read hundreds of thousands of joined rows. The database bears heavy load, JDBC transfers large payloads, heap grows, and latency becomes unpredictable.

### 3.1. Enable Fail-Fast to Avoid Running Hazardous Queries Accidentally

Hibernate provides a setting:

```properties
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
```

Or the direct Hibernate setting:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

When pagination combined with a collection fetch join leads to in-memory processing, this setting fails the query instead of silently taking the expensive path.

Verify the exact property name and behavior on your Hibernate version. In Spring Boot applications, the `spring.jpa.properties.` prefix forwards the property to Hibernate.

**This is a valuable guardrail in development/testing**, especially when code review cannot easily spot a repository method that has both `Pageable` and a collection fetch.

## 4. Does `DISTINCT` Solve Collection Fetch Pagination?

JPQL:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
```

`DISTINCT` can prevent duplicate root entities in results under certain semantics/provider versions. Hibernate 6 also automatically deduplicates root entity results from fetch joins in many cases.

However, this **does not eliminate SQL row multiplication**.

When SELECT includes columns from both order and line:

```text
order columns + line columns
```

each line has different values; SQL `DISTINCT` still keeps distinct rows. The database still cannot use `LIMIT 20` to yield 20 complete roots merely by eliminating duplicate rows.

Therefore:
- `DISTINCT` does not replace the strategy of paginating root IDs.
- Do not rely on post-read ORM deduplication to claim a query is efficient.
- Inspect the actual SQL, execution plan, and number of rows read.

## 5. To-One and To-Many Relationships Differ

A properly mapped `@ManyToOne` or `@OneToOne` usually does not multiply root rows because each root has at most one matching target.

Example:

```java
select o
from PurchaseOrder o
left join fetch o.customer
order by o.createdAt desc, o.id desc
```

can usually be combined with root pagination because the join does not make each order appear multiple times.

Conversely:

```java
select o
from PurchaseOrder o
left join fetch o.lines
```

can multiply rows by the number of lines.

### 5.1. Mapping Must Reflect Physical Cardinality

If code declares `@OneToOne` while the database lacks a unique constraint ensuring at most one target, the actual join can multiply rows. Both the query planner and Hibernate mapping would be relying on a false assumption.

For to-one associations, verify:
- Foreign keys and uniqueness are enforced properly.
- Data cardinality matches the mapping.
- No legacy data violates the one-to-one assumption.

## 6. Stable Ordering: `ORDER BY` Must Uniquely Order Each Root

Query:

```sql
SELECT id, created_at
FROM purchase_orders
ORDER BY created_at DESC
LIMIT 20 OFFSET 20;
```

lacks a unique order if multiple orders share the same `created_at`.

Example:

```text
Order#101 created_at=10:00
Order#102 created_at=10:00
Order#103 created_at=10:00
```

The database may return tied rows in any order depending on execution plan, indexes, parallelism, and physical layout.

Page 1 and Page 2 can repeat or drop orders even when no transaction modifies data.

### 6.1. Add a Unique Tie-Breaker

A more stable ordering:

```sql
ORDER BY created_at DESC, id DESC
```

Because `id` is unique, the pair `(created_at, id)` defines a deterministic order for each root.

JPQL:

```java
select o.id
from PurchaseOrder o
where o.tenantId = :tenantId
order by o.createdAt desc, o.id desc
```

**Every sort definition used for pagination should end with one or more keys that establish uniqueness**, typically the primary key.

### 6.2. Single `ORDER BY id` Can Be Enough

If the requirement only needs ordering by ID, `ORDER BY id ASC` establishes a total order because ID is unique. There is no need to sort additionally by timestamp.

However, if the requirement is “newest first”, sort by timestamp first and then use ID as the tie-breaker.

## 7. Null Ordering Is Also Part of the Sort Contract

If `created_at` is nullable, null placement can differ across DBMS/dialects or sort directions.

PostgreSQL supports:

```sql
ORDER BY created_at DESC NULLS LAST, id DESC
```

Do not rely on default null ordering if pagination must behave consistently across environments.

A better option for business data is declaring `created_at NOT NULL` if a record must always have a creation time.

If nulls must be allowed:
- Decide whether nulls come first or last.
- Include that rule in every page query and cursor.
- Use matching expressions/indexes.
- Test both null and non-null rows.

### 7.1. Cursors Must Encode Null Rank

Keyset pagination over a nullable sort field must know whether the cursor is in the null group or the non-null group. You can use a normalized sort key such as `(is_null_rank, created_at, id)`, or separate query branches for the two groups.

Encoding only `created_at=null` without encoding null ordering easily causes cursors to skip or repeat rows.

## 8. Most Common Strategy: Two Queries

For “page orders, along with all lines”, split the work:

1. Query A: fetch **IDs of root entities** matching the filter, sort, and page.
2. Query B: load those roots along with required collections, without applying pagination to the collection-fetch query.
3. Reorder Query B results according to the ID order from Query A because `IN (:ids)` does not preserve order.

Diagram:

```text
Request: page=2, size=20
           |
           v
Query A: filter + ORDER BY + LIMIT/OFFSET
           |
           v
20 root IDs, in page order
           |
           v
Query B: SELECT roots WHERE id IN (...)
        LEFT JOIN FETCH collection
           |
           v
Complete entity graphs
           |
           v
Restore original ID order
           |
           v
Return page
```

This lets the database limit roots first, and then load collections only for that exact set of roots.

## 9. Query A: Paginating Root IDs

JPQL example:

```java
@Query(
    value = """
        select o.id
        from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
        order by o.createdAt desc, o.id desc
        """,
    countQuery = """
        select count(o)
        from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
        """
)
Page<Long> findPageIds(
    @Param("tenantId") Long tenantId,
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

Spring Data applies offset/limit to the ID query per `Pageable`. The count query counts root orders without joining collections, so row counts are not multiplied.

### 9.1. Why Separate the Count Query?

`Page<T>` usually needs total elements/pages. If the main query joins `lines`, `count(*)` can count joined rows instead of orders.

Example:
- Order#1 has 5 lines.
- Order#2 has 2 lines.
- `count(*)` over the join returns 7.
- Total root orders is only 2.

If a join must be used in the count query, use `count(distinct o.id)` or rewrite with `exists` to avoid row multiplication.

## 10. Query A with Child Filters: Prefer `EXISTS`

Requirement: retrieve orders that have at least one line with SKU `ABC`.

A join query:

```java
select o.id
from PurchaseOrder o
join o.lines l
where l.sku = :sku
order by o.createdAt desc, o.id desc
```

can return the same `o.id` multiple times if an order has multiple lines with that SKU. Page IDs get duplicated and counts can also be wrong.

Use `EXISTS`:

```java
select o.id
from PurchaseOrder o
where o.tenantId = :tenantId
  and exists (
      select l.id
      from OrderLine l
      where l.order = o
        and l.sku = :sku
  )
order by o.createdAt desc, o.id desc
```

`EXISTS` answers “does this root have at least one matching child?” without multiplying root rows in the result.

### 10.1. Corresponding Count Query

```java
select count(o)
from PurchaseOrder o
where o.tenantId = :tenantId
  and exists (
      select l.id
      from OrderLine l
      where l.order = o
        and l.sku = :sku
  )
```

The count and ID queries must share identical filter semantics, including tenant, status, soft-delete visibility, authorization scope, and any business conditions.

## 11. Query B: Fetching the Graph for the ID List

After obtaining `ids`:

```java
@Query("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.customer
    left join fetch o.lines
    where o.id in :ids
    """)
List<PurchaseOrder> fetchPageWithLines(
    @Param("ids") Collection<Long> ids
);
```

Do not apply `Pageable`, `setFirstResult()`, or `setMaxResults()` here.

Query B may return multiple SQL rows due to joining `lines`, yet the number of root IDs was already bounded in Query A. Hibernate can hydrate complete collections for the roots on the page.

### 11.1. Do Not Run `IN (:ids)` When the List Is Empty

If Query A returns an empty page:

```java
if (ids.isEmpty()) {
    return Page.empty(pageable);
}
```

Do not rely on how the provider handles `IN ()`. Many DBMSs reject empty IN lists.

### 11.2. `IN` Does Not Preserve Order

Query:

```sql
SELECT *
FROM purchase_orders
WHERE id IN (105, 103, 104);
```

does not guarantee returning `105, 103, 104` in list order. If page ordering matters, restore the order after Query B or encode ordering in SQL using a derived table/`CASE`.

## 12. Restoring Query A's Order in Java

Service example:

```java
@Transactional(readOnly = true)
public Page<PurchaseOrder> findOrders(
        Long tenantId,
        OrderStatus status,
        Pageable pageable
) {
    Page<Long> idPage =
        repository.findPageIds(tenantId, status, pageable);

    List<Long> ids = idPage.getContent();

    if (ids.isEmpty()) {
        return new PageImpl<>(
            List.of(),
            pageable,
            idPage.getTotalElements()
        );
    }

    List<PurchaseOrder> fetched =
        repository.fetchPageWithLines(ids);

    Map<Long, PurchaseOrder> byId = fetched.stream()
        .collect(Collectors.toMap(
            PurchaseOrder::getId,
            Function.identity()
        ));

    List<PurchaseOrder> ordered = ids.stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .toList();

    return new PageImpl<>(
        ordered,
        pageable,
        idPage.getTotalElements()
    );
}
```

This is an illustrative pattern; add imports, constructors, and repository declarations matching your application.

### 12.1. Why Is `.filter(Objects::nonNull)` Present?

Between the two queries, a root may be deleted or stop matching the predicate due to a concurrent transaction if isolation does not hold a consistent snapshot. In that case, Query B does not find an ID that existed in Query A.

If executed inside an appropriate snapshot transaction, this situation occurs less often. If read-committed listing is accepted, decide whether to:
- Skip the vanished root and retain the total count from Query A.
- Retry the page.
- Return a warning/consistency token.
- Use stronger transaction isolation.

Do not silently treat this as normal if the screen requires strict snapshot consistency.

## 13. A More Complete Service with Page and Count

Structure:

```java
@Transactional(
    readOnly = true,
    isolation = Isolation.REPEATABLE_READ
)
public Page<PurchaseOrder> findOrders(
        Long tenantId,
        OrderStatus status,
        Pageable pageable
) {
    Page<Long> idPage =
        repository.findPageIds(tenantId, status, pageable);

    if (idPage.isEmpty()) {
        return new PageImpl<>(
            List.of(), pageable, idPage.getTotalElements()
        );
    }

    List<PurchaseOrder> fetched =
        repository.fetchPageWithLines(idPage.getContent());

    Map<Long, PurchaseOrder> byId = fetched.stream()
        .collect(Collectors.toMap(
            PurchaseOrder::getId,
            Function.identity()
        ));

    List<PurchaseOrder> ordered = idPage.getContent().stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .toList();

    return new PageImpl<>(
        ordered,
        pageable,
        idPage.getTotalElements()
    );
}
```

`REPEATABLE_READ` illustrates snapshot consistency, though exact semantics depend on the DBMS/transaction manager. In Spring, the isolation level usually applies only when starting a new transaction; a method joining an existing transaction may inherit the outer transaction's isolation.

If consistent snapshots across multiple queries are not required, you can use the default isolation and accept best-effort listing.

## 14. Do Not Fetch Multiple To-Many Collections in One Query

Example:

```java
select o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.tags
left join fetch o.attachments
```

If an order has:
- 5 lines.
- 4 tags.
- 3 attachments.

the join can generate up to \(5 \times 4 \times 3 = 60\) rows for a single root, depending on relationships and data.

This is **Cartesian multiplication**. It increases:
- Network payload.
- JDBC row processing.
- Hibernate hydration work.
- Heap pressure.
- Sort/distinct time.
- Risk of multiple-bag fetching exceptions with certain collection mappings.

### 14.1. Fetch Each Collection in a Separate Query

An alternative:
1. Query A fetches root IDs.
2. Query B fetches roots + lines.
3. Query C fetches tags for the same root IDs.
4. Query D fetches attachments if actually needed.

Within the same Persistence Context, Hibernate's identity map merges rows into the same root entities. There is no need to join all collections into one SQL statement.

### 14.2. DTO Read Models Can Be More Efficient Than Entity Graphs

If the screen only needs `orderNumber`, `status`, `lineCount`, and `total`, do not hydrate full `OrderLine` entities. Using a projection/DTO query with aggregates can save substantial work.

## 15. `Page`, `Slice`, and `List` in Spring Data JPA

| Return Type | Metadata | Usually Requires Count Query? | When Appropriate |
| --- | --- | --- | --- |
| `Page<T>` | Total elements/pages | Yes, if total must be determined | UI needs total page count |
| `Slice<T>` | Has next/previous slice | Usually no total count needed; reads one extra element | Infinite scroll or “Load more” |
| `List<T>` + `Pageable` | Current list only | Does not supply total automatically | Caller manages metadata |
| `Window<T>`/Scroll API | Continuation position per scroll model | Depends on API/strategy | Traversing large sets via keyset/offset |

`Page` is convenient, yet the count query can be noticeably expensive on large tables or complex filters. If the UI only needs to know whether more data exists, `Slice` is usually lighter.

### 15.1. `Slice` with Two-Phase Fetching

You can fetch `pageSize + 1` root IDs:
- If element `pageSize + 1` exists, `hasNext=true`.
- Drop the extra element.
- Fetch the graph for the remaining `pageSize` IDs.

This avoids the count query. The phase-two collection fetch query still has no pagination.

### 15.2. Do Not Confuse Page Size with Child Row Count

If page size is 20 orders and each order has 100 lines, the response can contain 2,000 line objects. Page size limits root entities, not total graph size.

If the graph grows too large, paginate child collections separately or return a summary first.

## 16. Sorting by a Collection Attribute Is a Separate Problem

Requirement:

> Fetch the 20 orders with the newest `OrderLine.createdAt` first.

You cannot simply write:

```java
order by line.createdAt desc
```

when an order has multiple lines. One root has multiple sort values; “the order of an order” is undefined.

You must define a rule:
- Sort by newest line: `MAX(line.createdAt)`.
- Sort by oldest line: `MIN(line.createdAt)`.
- Sort by highest-priced line: `MAX(line.unitPrice)`.
- Sort by a ranked representative child (e.g., newest line with tie-breaker).
- Sort by an attribute denormalized onto the root.

### 16.1. Sorting by Aggregate

PostgreSQL SQL:

```sql
SELECT
    o.id,
    MAX(l.created_at) AS latest_line_at
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
WHERE o.tenant_id = :tenantId
GROUP BY o.id
ORDER BY
    MAX(l.created_at) DESC NULLS LAST,
    o.id DESC
LIMIT :limit OFFSET :offset;
```

Each root has only one row after `GROUP BY`, so the database paginates root IDs accurately. The second query fetches the entity graph for the ID list.

The count query can count orders matching root filters; if filters depend on children, use `EXISTS` or `COUNT(DISTINCT o.id)` accordingly.

### 16.2. Sorting by a Selected Child Row

If you need to sort by “newest line” and also return information from that line, a window function can help:

```sql
WITH ranked_lines AS (
    SELECT
        l.order_id,
        l.created_at,
        l.id,
        ROW_NUMBER() OVER (
            PARTITION BY l.order_id
            ORDER BY l.created_at DESC, l.id DESC
        ) AS rn
    FROM order_lines l
),
root_page AS (
    SELECT
        o.id,
        rl.created_at AS latest_line_at
    FROM purchase_orders o
    LEFT JOIN ranked_lines rl
      ON rl.order_id = o.id
     AND rl.rn = 1
    WHERE o.tenant_id = :tenantId
    ORDER BY rl.created_at DESC NULLS LAST, o.id DESC
    LIMIT :limit OFFSET :offset
)
SELECT id
FROM root_page
ORDER BY latest_line_at DESC NULLS LAST, id DESC;
```

This is illustrative PostgreSQL SQL and must be adjusted for actual aliases/filters. Once root IDs are obtained, fetch the graph with a separate query.

## 17. Sorting by Collection and Count Queries

If the main query uses:

```sql
LEFT JOIN order_lines l ...
GROUP BY o.id
```

then the count query cannot simply keep `COUNT(*)`, because each order can have multiple lines before grouping.

Options:
- `SELECT COUNT(*) FROM purchase_orders o WHERE ...` if filters only apply to the root.
- Use `EXISTS` for child predicates.
- Use `COUNT(DISTINCT o.id)` when joining is necessary.
- Use a derived table counting root rows after aggregation if filter/sort semantics require it.

Counting **the exact unit the UI paginates** is the rule. If the UI displays orders, total must be the count of orders.

## 18. Filtering a Collection While Still Fetching the Complete Collection

A common mistake:

```java
select distinct o
from PurchaseOrder o
join fetch o.lines l
where l.sku = :sku
```

The intent might be “find orders with this SKU, then display all lines”. Yet the join condition can cause the query to return rows only for matching lines, and the collection may be hydrated incompletely depending on query/provider semantics.

Clear approach:
- Query A uses `EXISTS` to select roots having a matching line.
- Query B fetches all `o.lines` with no filter on the collection alias.

If you want to display **only matching lines**, return a separate DTO/projection or query child rows separately. Do not mark an entity collection as fully initialized when it actually holds only a subset.

## 19. Does `EntityGraph` Automatically Solve Collection Pagination?

Spring Data example:

```java
@EntityGraph(attributePaths = {"customer", "lines"})
Page<PurchaseOrder> findByTenantId(
    Long tenantId,
    Pageable pageable
);
```

`@EntityGraph` describes the fetch plan, yet the provider may implement it using joins or another strategy. If the collection is fetch-joined in SQL, row multiplication still occurs.

**EntityGraph is not a guarantee that the database limits root rows before collection expansion.**

For paged root queries:
- Fetching to-one associations is generally simpler.
- Large collections should be fetched in a second phase or via batch/subselect.
- Check actual SQL and enable `fail_on_pagination_over_collection_fetch` where appropriate.

## 20. Batch Fetching Instead of Collection Fetch Join

Hibernate supports batch fetching:

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "order")
@BatchSize(size = 50)
private List<OrderLine> lines;
```

Or setting:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=50
```

When multiple collections/proxies are accessed, Hibernate can group IDs into an `IN (...)` query instead of issuing a separate SELECT per root.

Advantages:
- Root page query keeps pagination simple.
- Collections load in batches.
- Avoids join multiplication on the root query.

Trade-offs:
- If code accesses collections for every root, extra query(s) still run.
- May load collections the UI does not strictly need.
- Batch size must fit DBMS parameter limits and workload.

## 21. `FetchMode.SUBSELECT`

Hibernate can load collections for a group of owners using subselect fetching:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order")
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines;
```

When one collection is initialized, Hibernate can use a query derived from the earlier owners query to load collections for eligible owners in the Persistence Context.

Advantages:
- Reduces N+1 for a group of root entities.
- Does not multiply root rows in the initial page query.

Drawbacks:
- May load more collections than intended.
- Subselect query depends on the original owner query and persistence context.
- Must verify query plan, filters, and paging behavior in your actual version.

Batch fetching and subselect fetching are alternatives to measure; they do not replace determining page roots accurately.

## 22. DTO Projection: When Managed Entity Graphs Are Unneeded

A display list can use a DTO:

```java
public record OrderRow(
    Long id,
    String orderNumber,
    String status,
    BigDecimal total,
    Instant createdAt,
    long lineCount
) {}
```

JPQL projection:

```java
select new com.example.dto.OrderRow(
    o.id,
    o.orderNumber,
    o.status,
    o.total,
    o.createdAt,
    count(l)
)
from PurchaseOrder o
left join o.lines l
where o.tenantId = :tenantId
group by
    o.id,
    o.orderNumber,
    o.status,
    o.total,
    o.createdAt
order by o.createdAt desc, o.id desc
```

Each root is grouped into one DTO row. This query can be paginated if SQL/JPQL grouping semantics are valid.

If line detail lists are needed, fetch them separately via:

```java
select new com.example.dto.OrderLineRow(
    l.order.id, l.id, l.sku, l.quantity
)
from OrderLine l
where l.order.id in :orderIds
order by l.order.id, l.id
```

Then group DTOs by `orderId` in Java.

### 22.1. DTO Queries Are Usually Great for Read-Heavy Screens

Benefits:
- No full persistence context needed.
- No unintended lazy loading.
- Only needed columns fetched.
- Clear aggregation/filtering/sorting.
- Easy payload bounding.

Trade-off: the caller must assemble the read model and cannot use the DTO as a managed entity for updates.

## 23. Keyset Pagination (Seek Pagination)

Offset pagination:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 100000;
```

can force the database to locate/traverse a large number of rows before returning a deep page. Furthermore, inserts/deletes near the front of the list can shift offset positions.

Keyset pagination determines the next page using the **sort key of the last element from the previous page**.

With sort:

```sql
ORDER BY created_at DESC, id DESC
```

the cursor contains:
- `lastCreatedAt`
- `lastId`

Next query:

```sql
SELECT id, created_at
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND id < :lastId
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT :pageSizePlusOne;
```

The `<` condition is because both sort keys are `DESC`. For `ASC`, the comparison flips to `>`.

### 23.1. Why Include ID in the Cursor?

If the cursor only holds `created_at`, rows sharing the same timestamp as the last row of the page can be skipped or duplicated.

The predicate must compare **the entire tuple of sort keys** in exact order, including the unique tie-breaker.

### 23.2. Keyset Is Not an Encoded Offset

A cursor is not a page number. It describes a boundary after/before a row in a defined ordering. APIs typically return an opaque `nextCursor` rather than `page=5000`.

## 24. Keyset Pagination with Multiple Sort Columns

Example:

```sql
ORDER BY priority DESC, created_at ASC, id ASC
```

Cursor holds `(lastPriority, lastCreatedAt, lastId)`.

“After cursor” condition:

```sql
WHERE
       priority < :lastPriority
    OR (
        priority = :lastPriority
        AND created_at > :lastCreatedAt
    )
    OR (
        priority = :lastPriority
        AND created_at = :lastCreatedAt
        AND id > :lastId
    )
```

Each comparison must match the sort direction of its own column. A common mistake is using the same `<` operator for every column despite mixed sort directions.

For multiple columns or nullable keys, a query builder/cursor codec should generate predicates from a canonical sort definition instead of hand-writing error-prone variants.

## 25. Keyset Pagination with Nullable Columns

Suppose `created_at` is nullable and sorted:

```sql
ORDER BY created_at DESC NULLS LAST, id DESC
```

A cursor must distinguish:
1. Currently in the `created_at IS NOT NULL` group.
2. Currently in the `created_at IS NULL` group.

While the cursor is non-null, subsequent rows include:
- `created_at < cursorCreatedAt`.
- Same timestamp with `id < cursorId`.
- All rows where `created_at IS NULL`, since nulls come last.

Once the cursor is in the null group, only null rows with `id < cursorId` remain.

You can write two predicate branches or create an explicit sort rank:

```sql
ORDER BY
    CASE WHEN created_at IS NULL THEN 1 ELSE 0 END ASC,
    created_at DESC,
    id DESC
```

The cursor must then include the null-rank alongside the other values. Using this expression may affect index usage; consider a generated column/functional index per DBMS.

## 26. Keyset Queries with Child Filters

Keyset also pairs well with `EXISTS`:

```sql
SELECT o.id, o.created_at
FROM purchase_orders o
WHERE o.tenant_id = :tenantId
  AND EXISTS (
      SELECT 1
      FROM order_lines l
      WHERE l.order_id = o.id
        AND l.sku = :sku
  )
  AND (
      o.created_at < :lastCreatedAt
      OR (
          o.created_at = :lastCreatedAt
          AND o.id < :lastId
      )
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :pageSizePlusOne;
```

Then the second query fetches collections for the selected root IDs.

If the sort key depends on a child aggregate, the cursor must include the computed aggregate value (e.g., `latestLineAt`) and ID. Ensure the exact same aggregate is evaluated consistently in both the predicate and `ORDER BY`.

## 27. Does Keyset Solve Every Concurrent Data Issue?

Keyset avoids many offset-shift issues when new rows are inserted ahead of the current position. However, it **does not create an immutable snapshot**.

For example:
- An unread order's `created_at` is updated, moving it past the cursor.
- An already-read order's `priority` changes, making it reappear or vanish from remaining pages.
- A child is added, changing the `MAX(line.created_at)` used for sorting.
- A row is deleted between two pages.

When sort keys are immutable after creation (e.g., `created_at`, `id`) and filters are stable, keyset yields more reliable continuation behavior.

If reports require an exact snapshot, establish a snapshot boundary:
- Snapshot transaction isolation within one long transaction (usually unsuitable for multi-request HTTP pagination).
- Application-managed `asOf`/version boundary.
- Export job materializing a fixed list of IDs.
- Temporal data model or materialized snapshot.

Do not claim keyset guarantees “every page belongs to the same snapshot” when underlying data can mutate.

## 28. Offset Pagination Still Has Its Place

Offset works well when:
- The dataset is small/moderate.
- The UI needs to jump directly to page N.
- Sorts/filters rarely shift.
- Count queries are cheap.
- Indexes are solid and page depth is shallow.

Keyset works well when:
- Infinite scrolling.
- Traversing feeds/timelines.
- Large datasets and deep pages.
- Ordering has clear cursor keys.
- Jumping arbitrarily to page 500 is unnecessary.

The two techniques solve different goals. Keyset does not always replace numbered pages.

### 28.1. Offset + Unique Ordering Can Still Shift Pages on Inserts/Deletes

`ORDER BY created_at DESC, id DESC` makes ordering deterministic at a given snapshot, yet if a new row is inserted at the top between two HTTP requests, subsequent page offsets shift by one position.

Stable sort ordering and stable multi-request snapshots are **two separate problems**.

## 29. The Count Query Can Be the Most Expensive Part of `Page`

Data query:

```sql
SELECT id
FROM purchase_orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

can stop early thanks to an index.

Count:

```sql
SELECT COUNT(*)
FROM purchase_orders
WHERE tenant_id = :tenantId;
```

may have to count many rows, especially with complex filters/joins.

If the UI only needs “is there a next page”, use `Slice` or query `pageSize + 1` IDs. Do not compute total pages simply because repositories return `Page` by default.

### 29.1. Do Not Replace Count with an Estimate Without Changing the API Contract

Database statistics/approximate counts can be faster but are not exact. If used, the UI/API must indicate it is an estimate; do not return an approximate figure under an exact `totalElements` contract.

## 30. Indexes for Root Pagination

For the query:

```sql
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 20
```

PostgreSQL can leverage an index:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

With a child filter:

```sql
EXISTS (
    SELECT 1
    FROM order_lines l
    WHERE l.order_id = o.id
      AND l.sku = ?
)
```

you may need an index:

```sql
CREATE INDEX idx_order_lines_order_sku
ON order_lines (order_id, sku);
```

The best index depends on selectivity and access plan; if the query drives from a highly selective SKU, `(sku, order_id)` may make more sense.

### 30.1. Indexes Must Match Predicates and Sort Order

Common guidelines:
- Equality predicates first in the composite index.
- Sort columns next in matching order.
- Unique tie-breaker last.
- Child FK/filter index for `EXISTS`/joins.
- Partial indexes when queries target only active rows and the DBMS supports them.

Do not create an index for every sort combination without measuring storage/write costs.

## 31. Verify with `EXPLAIN`/Execution Plans

On PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM purchase_orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 1000;
```

Compare:
- Rows scanned vs. rows returned.
- Index Scan vs. Seq Scan.
- Sort nodes and memory/disk spills.
- Buffers hit/read.
- Actual time.
- Rows removed by filter.

With keyset:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM purchase_orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND (
      created_at < TIMESTAMP '2026-01-01 10:00:00'
      OR (
          created_at = TIMESTAMP '2026-01-01 10:00:00'
          AND id < 9000
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

This is illustrative SQL. Data, statistics, indexes, DB version, and parameter selectivity determine the real plan.

## 32. Batch Fetching and Two-Phase Fetching: Choose by Use Case

| Strategy | Query Shape | Strengths | Risks |
| --- | --- | --- | --- |
| Collection fetch join + page | Single join + limit query | Short to write | Broken collection pagination / pushed into memory |
| Two-phase ID then graph | Query page IDs, query fetch graph | Accurate root page, full graph | More round trips, must restore order |
| Batch fetching | Page roots, load collections in batches | Avoids row multiplication | Multiple queries, may over-fetch |
| Subselect fetching | Page roots, collection subselect | Reduces N+1 | Depends on owner query/persistence context |
| DTO projection | Single aggregate/projection query | Minimal hydration, compact payload | Not a managed graph |
| Window/CTE native SQL | Paginate root relation in DB | Strong sort/aggregate control | DB-specific, more complex |

No single fetch strategy is optimal for every screen.

## 33. `@OrderBy` and `@OrderColumn` Do Not Replace Root Ordering

Collection:

```java
@OneToMany(mappedBy = "order")
@OrderBy("createdAt DESC, id DESC")
private List<OrderLine> lines;
```

`@OrderBy` defines the order of elements inside the collection when loaded per mapping/provider. It does not determine the order of `PurchaseOrder` roots on a page.

`@OrderColumn` persists list position in the DB, which differs from sorting by an attribute. If positions shift, the ORM may issue UPDATEs for many child rows.

You must provide:
- Separate root `ORDER BY`.
- Separate collection ordering.
- Unique tie-breakers for both when deterministic order is required.

## 34. Pagination with Composite Primary Keys

If the root entity has a composite ID:

```java
@EmbeddedId
private OrderKey id;
```

Phase one must select the full key, not just part of the ID. Phase two must filter by the exact set of composite keys.

Some DBMSs support row-value constructors:

```sql
WHERE (tenant_id, order_number)
      IN ((:tenant1, :number1), (:tenant2, :number2))
```

JPQL/provider support for tuple `IN` is limited. Options include:
- `OR` predicates per key pair.
- Temporary/staging table.
- CTE/`VALUES` table in native SQL.
- A stable surrogate key if schema permits.

Restoring order must also map by proper composite key equality (`equals`/`hashCode` of the embedded ID).

## 35. Page Graph Fetching and `IN` Parameter Limits

A page of 2,000 root IDs produces:

```sql
WHERE id IN (?, ?, ..., ?)
```

Many DBMSs/drivers limit bind parameters or query size. Split Query B into chunks:

```text
ids 1..500
ids 501..1000
ids 1001..1500
ids 1501..2000
```

Then merge results into an ID map and restore the order from Query A.

However, a page size of 2,000 roots with large collections is likely poor API design. Bound payload/page size by returned data volume, not just root row count.

## 36. Do Not Let Collection Lazy Loading Trigger Queries Outside the Transaction

A page returning entities with lazy collections:

```java
Page<PurchaseOrder> orders = service.findOrders(...);
```

After the transaction closes, a serializer accessing `order.getLines()` can trigger `LazyInitializationException` or N+1 if Open Session in View remains open.

Options:
- Fetch the needed graph inside the service transaction (two-phase/batch).
- Map to DTOs inside the transaction.
- Disable OSIV if the architecture enforces explicit database access boundaries.
- Do not serialize arbitrary entity graphs.

Do not “solve” pagination by enabling OSIV and letting the JSON serializer fire hundreds of SELECTs.

## 37. Paginated DTOs with Nested Collections

If the API needs:

```json
{
  "id": 105,
  "orderNumber": "PO-105",
  "lines": [
    {"id": 1, "sku": "A"},
    {"id": 2, "sku": "B"}
  ]
}
```

you can:
1. Fetch page DTOs/root IDs.
2. Query lines for those IDs.
3. Group lines by `orderId`.
4. Build the response DTOs.

Grouping example:

```java
Map<Long, List<OrderLineDto>> linesByOrder =
    lineDtos.stream().collect(
        Collectors.groupingBy(OrderLineDto::orderId)
    );

List<OrderDto> result = orderRows.stream()
    .map(row -> new OrderDto(
        row.id(),
        row.orderNumber(),
        linesByOrder.getOrDefault(row.id(), List.of())
    ))
    .toList();
```

This is a clean way to limit roots while still returning needed child rows. If each order has thousands of lines, a dedicated endpoint to paginate lines may be required.

## 38. Filters, Tenant Scope, and Soft Delete Must Match Across Every Phase

Suppose Query A filters by:
- `tenant_id`.
- `deleted=false`.
- `status`.
- organization access permissions.

Yet Query B only writes:

```sql
WHERE id IN (:ids)
```

If IDs came from Query A and the DB did not change, this might work. Still, for tenant/security defense-in-depth and race protection, Query B should keep appropriate scoping when needed:

```java
where o.tenantId = :tenantId
  and o.deleted = false
  and o.id in :ids
```

If Hibernate `@SoftDelete` appends a restriction automatically, verify it applies to Query B as well as admin/native paths as designed.

**Never take page IDs from a tenant query and fetch by ID without the tenant condition** in models allowing ID collisions or untrusted query boundaries.

## 39. Consistency Between Query A and Query B

Two-phase fetching uses at least two SELECT statements. Under `READ COMMITTED` isolation, each statement can observe a different snapshot.

Example:
1. Query A selects Order#105.
2. Another transaction deletes Order#105 or changes its tenant/status.
3. Query B no longer finds Order#105.

Or:
1. Query A selects Order#105.
2. Another transaction adds an OrderLine.
3. Query B sees a collection newer than the root page snapshot.

If the UI accepts “latest data at graph-fetch time”, this can be valid behavior.

If a consistent page is required:
- Run both queries inside the same transaction with appropriate snapshot isolation (e.g., PostgreSQL `REPEATABLE READ`).
- Or use a version/snapshot token.
- Or materialize an ID list for exports/reports.
- Avoid mass locking just to render a list screen when unnecessary.

### 39.1. Count Queries Also Belong to the Consistency Question

Spring Data `Page` may run a separate count query. If data changes between the ID query and count query under `READ COMMITTED`, `content.size`, `totalElements`, and `hasNext` may reflect different snapshots.

That is not necessarily a provider bug; it is a consequence of multiple statements and isolation policy.

## 40. Stable Ordering Does Not Guarantee a Snapshot Across Multiple HTTP Requests

Even if each page query runs inside its own repeatable-read transaction, page 1 and page 2 are two separate transactions.

If traversing a fixed dataset across multiple requests is required, a cursor/snapshot model is needed:
- `asOfCreatedAt`/high-watermark if sort keys fit.
- Snapshot ID list created once.
- Managed database snapshot/temporal version boundary.
- Export job materializing the result set.

Keyset + immutable sort keys reduce shifting, yet do not freeze filter membership.

## 41. Window Functions Can Paginate Roots and Child Summaries in One SQL Statement

PostgreSQL example:

```sql
WITH root_rows AS (
    SELECT
        o.id,
        o.created_at,
        ROW_NUMBER() OVER (
            ORDER BY o.created_at DESC, o.id DESC
        ) AS page_row
    FROM purchase_orders o
    WHERE o.tenant_id = :tenantId
      AND o.status = :status
),
page_ids AS (
    SELECT id, created_at, page_row
    FROM root_rows
    WHERE page_row BETWEEN :firstRow AND :lastRow
)
SELECT
    p.id,
    p.created_at,
    l.id AS line_id,
    l.sku,
    l.quantity
FROM page_ids p
LEFT JOIN order_lines l ON l.order_id = p.id
ORDER BY p.page_row, l.id;
```

`ROW_NUMBER()` numbers root rows before joining the collection. The final SQL still returns multiple rows per root, yet only for the root IDs on the page.

This can be effective for read models/reporting, though:
- It is DB-specific native SQL.
- DTO result mapping is more complex.
- Count query is separate.
- Hydrating a managed entity graph from a complex projection is generally inadvisable.
- Sort/filter expressions must match the page cursor.

## 42. `DISTINCT ON`, Lateral Joins, and Database-Specific Tools

PostgreSQL offers `DISTINCT ON`:

```sql
SELECT DISTINCT ON (o.id)
    o.id,
    l.created_at AS latest_line_at,
    l.id AS latest_line_id
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
ORDER BY
    o.id,
    l.created_at DESC,
    l.id DESC;
```

This selects one representative child per root, though `DISTINCT ON` requires a matching `ORDER BY` structure. Another query/CTE is then needed to sort roots by `latest_line_at` and paginate.

Lateral joins and window functions can likewise pick a representative child. Use them only when the query plan and business sort definition are clear; do not use vendor-specific SQL just to avoid a simple ID query.

## 43. Spring Data Keyset Scrolling

Spring Data provides scrolling abstractions in recent versions, such as `ScrollPosition`, `Window<T>`, and keyset-based scrolling for eligible queries/methods.

Concept:
- Query returns a `Window<T>`.
- `ScrollPosition` describes the continuation position.
- Keyset position extracts sort properties from the last window element.
- Sort must be deterministic and include keys sufficient to distinguish rows.
- Projections must include the sort properties needed by the cursor.
- Not every query method/JPQL/native query supports all scrolling modes.

Read the reference docs for your exact Spring Data version before designing a public cursor API. Do not assume `Pageable` and keyset scrolling are the same abstraction.

## 44. A Repository Pattern for Two-Phase Pagination

Interface example:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            select o.id
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and o.status = :status
            order by o.createdAt desc, o.id desc
            """,
        countQuery = """
            select count(o)
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and o.status = :status
            """
    )
    Page<Long> findPageIds(
        Long tenantId,
        OrderStatus status,
        Pageable pageable
    );

    @Query("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.customer
        left join fetch o.lines
        where o.tenantId = :tenantId
          and o.id in :ids
        """)
    List<PurchaseOrder> fetchGraph(
        Long tenantId,
        Collection<Long> ids
    );
}
```

Service:

```java
@Transactional(readOnly = true)
public Page<PurchaseOrder> findPage(
        Long tenantId,
        OrderStatus status,
        Pageable pageable
) {
    Page<Long> idPage =
        repository.findPageIds(tenantId, status, pageable);

    if (idPage.getContent().isEmpty()) {
        return new PageImpl<>(
            List.of(), pageable, idPage.getTotalElements()
        );
    }

    List<PurchaseOrder> loaded =
        repository.fetchGraph(tenantId, idPage.getContent());

    Map<Long, PurchaseOrder> byId = loaded.stream()
        .collect(Collectors.toMap(
            PurchaseOrder::getId,
            Function.identity()
        ));

    List<PurchaseOrder> ordered = idPage.getContent().stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .toList();

    return new PageImpl<>(
        ordered, pageable, idPage.getTotalElements()
    );
}
```

Notes:
- The JPQL sort in Query A is the primary source of ordering.
- Query B applies no pagination.
- Query B preserves tenant scope.
- `IN` does not preserve order, so the service reorders.
- The count query must share identical filters.
- If IDs are empty, skip Query B.
- With composite keys, phase-two filtering changes.
- If multiple collections are needed, consider separate queries instead of joining all of them.

## 45. Common Mistakes and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Page size 20 returns only 3 orders | SQL limit is capping joined rows | Paginate root IDs first |
| Hibernate reads huge row counts for a small page | In-memory pagination over collection fetch | Enable fail setting, use two-phase |
| Orders repeat on a page | Child join produces duplicate root IDs | `EXISTS`, `DISTINCT` root IDs, or count distinct |
| Total count exceeds order count | `COUNT(*)` over collection join | Count roots or `COUNT(DISTINCT root.id)` |
| Orders repeat across page 1 and page 2 | Non-unique sort key | Add primary key tie-breaker |
| Deep pages are very slow | Large `OFFSET` | Keyset/seek pagination |
| Order lines missing after fetch | Collection join was filtered/limited | Fetch graph separately without subset filter |
| EntityGraph is still slow | Provider joins collection and paginates | Inspect SQL, two-phase/batch |
| Two collections produce huge row counts | Cartesian multiplication | Fetch each collection separately |
| Multiple bag exception | Fetch-joining multiple bag collections | Split queries; intentional Set/order mapping |
| Query B results out of order | `IN` does not guarantee order | Reorder by Query A IDs |
| Wrong `Page` total | Count query differs in filters or multiplies rows | Sync predicates/count distinct |
| Empty page throws SQL error | `IN ()` | Skip phase two |
| Root vanishes between two queries | Concurrent transaction, `READ COMMITTED` | Snapshot isolation or best-effort policy |
| Cursor skips rows with equal timestamps | Cursor holds only timestamp | Include unique tie-breaker |
| Keyset fails with mixed ASC/DESC | Predicate uses wrong comparison direction | Generate lexicographic predicate per key |
| Null sort causes repeats/skips | Undefined null ordering/cursor rank | Explicit null order and complete cursor |
| Sorting by child is ambiguous | Root has multiple child sort values | MIN/MAX or select representative child |
| Filtering child leaves collection incomplete | Filtered join fetch alias | `EXISTS` in root query, fetch full collection later |
| Native query omits tenant filter | No automatic ORM predicate | Explicit tenant/deleted/authorization conditions |
| Count query slows down API | Total count is too expensive | `Slice`/keyset or explicit async/approx total contract |
| JSON response triggers N+1 | Lazy collections accessed outside service | DTO or controlled fetch inside transaction |
| Two pages shift on inserts | Offset shifted | Keyset or snapshot boundary |
| Phase-two query exceeds bind limit | Overly large IN list | Chunk IDs or design smaller pages |
| Sorting by aggregate is slow | Missing index/poor query plan | Aggregate/index/materialized read model |

## 46. Process for Choosing a Pagination Strategy

**Step 1 — Identify the root unit.** Is the UI paginating Orders, Lines, or DTO rows? Do not let a join decide implicitly.

**Step 2 — Identify associations to display.** Only to-one, one collection, multiple collections, or summaries?

**Step 3 — Check cardinality.** How many children can a root have? Is there a risk of Cartesian multiplication?

**Step 4 — Write the root query first.** Filters, tenant/security scope, and deterministic `ORDER BY` must be correct before fetching collections.

**Step 5 — Use `EXISTS` for “has a matching child” conditions.** Avoid multiplying root IDs.

**Step 6 — Choose offset or keyset.** Does the UI need jump-to-page or only next/previous? How large is the dataset?

**Step 7 — Guarantee a total order.** Sort columns + unique tie-breaker + explicit null ordering.

**Step 8 — Choose how to load the graph.** Two-phase, batch fetch, subselect, DTO, or SQL window functions.

**Step 9 — Count roots accurately.** Do not count joined child rows.

**Step 10 — Handle consistency.** Which transaction wraps multi-phase queries? Is a snapshot required?

**Step 11 — Inspect indexes and execution plans.** Measure deep offsets, keyset queries, and child filters with production-like data.

**Step 12 — Check payload size.** 20 roots can hold thousands of children; keep page sizes reasonable.

**Step 13 — Test concurrent writes.** Inserts, deletes, and sort-key updates between requests.

**Step 14 — Inspect actual Hibernate SQL.** Do not rely only on annotations, method names, or ORM assumptions.

## 47. Scenario Exercises

### Exercise 1 — Wrong Page Size

An order has 8 lines. The SQL fetch join uses `LIMIT 10`. Why might the page not have 10 orders?

**Answer:** The SQL limit applies to joined rows; the first 8 rows may belong to a single root, leaving later roots out.

### Exercise 2 — Is `DISTINCT` Enough?

Does adding `select distinct o` to a collection fetch join guarantee accurate SQL root pagination?

**Answer:** No. Different child columns keep joined rows distinct; post-query entity deduplication cannot undo a SQL limit already applied to rows.

### Exercise 3 — Fail Fast

Which property makes Hibernate fail when pagination is forced into memory over a collection fetch?

**Answer:** `hibernate.query.fail_on_pagination_over_collection_fetch=true` (Spring Boot: `spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true`) on supported versions.

### Exercise 4 — Stable Ordering

Is `ORDER BY created_at DESC` deterministic when multiple rows share the same timestamp?

**Answer:** No. Add a unique tie-breaker, such as `id DESC`.

### Exercise 5 — Count Query

Order#1 has 5 lines, Order#2 has 2 lines. `COUNT(*)` over the join returns 7. The UI needs total orders. What should you do?

**Answer:** Count root rows without joining, or use `COUNT(DISTINCT o.id)` if a join is required.

### Exercise 6 — Child Filtering

You want orders with SKU ABC and to display all their lines. Which query is better: join fetch + where SKU, or root `EXISTS` followed by a separate collection fetch?

**Answer:** `EXISTS` in the root IDs phase, then fetch the complete collection separately.

### Exercise 7 — Query B Reorders Results

Query A returns IDs `[9, 3, 7]`; Query B uses `IN (9,3,7)` and returns `[3,7,9]`. Is this a database bug?

**Answer:** No. `IN` does not guarantee ordering. Restore the order from Query A's list.

### Exercise 8 — Two Collections

Order has `lines` and `tags`. Fetch-joining both multiplies rows by 5×4. Solution?

**Answer:** Fetch each collection in a separate query, use batch/subselect, or use DTOs.

### Exercise 9 — Keyset Cursor

Sort is `(createdAt DESC, id DESC)`. The next predicate only checks `createdAt < :lastCreatedAt`. What happens to rows sharing the same timestamp?

**Answer:** Remaining rows with a timestamp equal to the cursor are skipped. Add the ID comparison branch.

### Exercise 10 — Mixed Sort Directions

Sort is `priority DESC, createdAt ASC, id ASC`. Can you use `<` for all three columns?

**Answer:** No. Lexicographic predicates must match each column's sort direction.

### Exercise 11 — Offset and Inserts

Page 1 read 20 rows; a new row is inserted at the top of the list; the client fetches page 2 with `OFFSET 20`. Can a row repeat?

**Answer:** Yes. The insert shifts offset positions. Keyset reduces this issue with stable sort keys.

### Exercise 12 — Keyset and Mutable Sort Keys

An already-read order has its `priority` updated, moving it past the cursor. Does keyset guarantee no repeats/skips?

**Answer:** No. Keyset does not freeze a snapshot when sort keys change.

### Exercise 13 — `Page` vs. `Slice`

The UI only needs a “Load more” button, not total pages. What should you choose?

**Answer:** `Slice` or a keyset window, avoiding an unnecessary count query.

### Exercise 14 — EntityGraph

Does `@EntityGraph(attributePaths={"lines"})` on a method returning `Page<Order>` guarantee root pagination?

**Answer:** No. The provider can still join the collection and hit the same problem. Inspect the SQL/fetch plan.

### Exercise 15 — Batch Fetching

You want to page roots without joining lines, yet reduce N+1 when accessing collections. What can you use?

**Answer:** `@BatchSize` or `hibernate.default_batch_fetch_size`, or `FetchMode.SUBSELECT` depending on workload.

### Exercise 16 — Count and Concurrent Writes

The ID query runs first, then the count query runs after a new order is inserted under `READ COMMITTED`. Can total differ from the content snapshot?

**Answer:** Yes. Separate statements can see different snapshots; use snapshot isolation if consistency is required.

### Exercise 17 — Sorting by Child

An order has multiple lines, and the requirement is sorting by `line.createdAt`. Why must an aggregate/representative be defined?

**Answer:** A root has multiple child timestamps, so there is no single sort value unless a rule like MAX/MIN/latest child is chosen.

### Exercise 18 — Composite ID

Root uses `@EmbeddedId`. Phase two filters by only one component of the ID. Is this safe?

**Answer:** Not if that component is not unique. You must preserve the full composite key.

### Exercise 19 — Empty IDs

Query A returns an empty list, and code still calls `WHERE id IN :ids`. What is the risk?

**Answer:** The provider/DB may emit invalid empty `IN` SQL. Return an empty page without running Query B.

### Exercise 20 — Collection Consistency

Query A fetches Order#100; another transaction adds Line#9 before Query B runs. Can Query B see Line#9 even though it did not exist when Query A ran?

**Answer:** Yes, under isolation levels that give each statement a fresh snapshot, such as PostgreSQL `READ COMMITTED`. Use appropriate transaction snapshots if a consistent graph is required.

## 48. Official References

- [Hibernate ORM User Guide — Fetching](https://docs.hibernate.org/orm/7.2/userguide/html_single/#fetching): join fetching, batch fetching, subselect fetching, and fetch strategies.
- [Hibernate ORM User Guide — HQL/JPQL joins and fetch joins](https://docs.hibernate.org/orm/7.2/querylanguage/html_single/): join semantics, fetch joins, distinct, and query behavior.
- [Hibernate ORM User Guide — Batch fetching](https://docs.hibernate.org/orm/7.2/userguide/html_single/#batch-fetching): `@BatchSize`, default batch fetch size.
- [Hibernate ORM Javadocs — `BatchSize`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/BatchSize.html): batch fetching annotation.
- [Hibernate ORM Javadocs — `Fetch`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/Fetch.html): Hibernate fetch mode customization.
- [Hibernate ORM Configuration — Query settings](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/cfg/QuerySettings.html): query settings including pagination over collection fetch behavior for supported versions.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): query pagination, fetch joins, entity graphs, and relationship mapping.
- [Spring Data JPA Reference — Paging, Sorting and Limiting](https://docs.spring.io/spring-data/jpa/reference/repositories/query-methods-details.html): `Pageable`, `Page`, `Slice`, sort, and query method behavior.
- [Spring Data Commons Reference — Scrolling](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html): `ScrollPosition`, `Window`, and keyset-based scrolling.
- [PostgreSQL Documentation — LIMIT and OFFSET](https://www.postgresql.org/docs/current/queries-limit.html): pagination and need for predictable `ORDER BY`.
- [PostgreSQL Documentation — Indexes and ORDER BY](https://www.postgresql.org/docs/current/indexes-ordering.html): index ordering and sort direction.
- [PostgreSQL Documentation — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html): `ROW_NUMBER()` and partitioned ranking.
- [PostgreSQL Documentation — EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): execution plans and performance diagnosis.
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshot visibility and concurrent changes.

**Version note:** Pagination behavior combined with collection fetching, in-memory pagination warnings, `fail_on_pagination_over_collection_fetch`, fetch strategies, and Spring Data scrolling depend on Hibernate/Spring Data versions. SQL `NULLS LAST`, window functions, CTEs, and index examples in this lesson use PostgreSQL; adapt them if using MySQL, Oracle, or SQL Server. Always inspect generated SQL and run integration tests on your application's actual DBMS/dialect.

## Conclusion

Correct pagination with to-many relationships begins by identifying **the root entity as the unit of a page**. Collection fetch joins multiply root rows; SQL `LIMIT`/`OFFSET` on the join does not equal limiting root count, while Hibernate in-memory pagination can read data far beyond the page size. For entity graphs requiring collections, the standard and controllable strategy is **querying root IDs with filters + deterministic ordering + pagination, then fetching the graph for those IDs and restoring the original order**.

Ordering must be a total order: all sort columns need explicit null rules and a unique tie-breaker. For deep traversal, keyset pagination using a cursor containing all sort keys avoids heavy offset costs and reduces page shifting from inserts at the top; however, it does not automatically create a snapshot when sort keys or membership change.

Finally, counts must count roots, multiple collections should be loaded strategically, and every phase must share the same tenant/security/filter scope. Inspect real SQL, execution plans, concurrency, and payloads on a production-equivalent database; a repository method returning `Page<T>` does not automatically guarantee correct pagination when the entity graph includes collections.
