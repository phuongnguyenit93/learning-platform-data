# Keyset Pagination for Large Growing Datasets

When a table grows to millions of rows, pagination with a large `OFFSET` can become expensive because the database has to traverse many rows before returning the desired slice. Keyset pagination—often called seek pagination—uses the values from the last row of the previous page as the boundary for the next page.

In MyBatis, this is implemented using SQL with explicit key conditions, parameters bound via `#{...}`, and a stable sort order. The full benefit only materializes when the key, filters, and index are designed to match; swapping `OFFSET` for an arbitrary condition is not enough.

## 1. Why can deep OFFSET be slow?

Example:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = #{tenantId}
  AND status = #{status}
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 500000;
```

Even though only 50 rows are returned, the execution plan may have to scan or process a large number of rows to discard the first 500,000 positions. Exact cost depends on indexes, filter predicates, and how the database executes the query, but increasing depth generally increases work.

With keyset pagination, the next query expresses:

> Fetch 50 rows positioned after the key pair of the last row I received.

```sql
WHERE created_at < #{lastCreatedAt}
   OR (created_at = #{lastCreatedAt} AND id < #{lastId})
```

With an appropriate index and plan, the database can seek directly to that key region rather than counting past all preceding positions.

Keyset is well suited for "next page" flows, infinite scrolling, or sequential batch reading. It does not natively support jumping directly to page 10,000.

## 2. Mandatory requirement: ordering must be deterministic

Sorting by timestamp alone may be insufficient:

```sql
ORDER BY created_at DESC
```

Multiple orders can share the exact same `created_at`. If the cursor only holds the last row's timestamp, `< lastCreatedAt` will skip any remaining rows with that same timestamp.

A tie-breaker key must be added, such as a unique ID:

```sql
ORDER BY created_at DESC, id DESC
```

Illustrative data:

| created_at | id | Position |
|---|---:|---:|
| 10:00:00 | 105 | 1 |
| 10:00:00 | 104 | 2 |
| 10:00:00 | 103 | 3 |
| 09:59:00 | 99 | 4 |

If the first page fetches two rows, the cursor must contain both timestamp `10:00:00` and ID `104`. The next page starts at ID 103 rather than skipping the entire `10:00:00` group.

A good sort key should have:

- A deterministic total ordering, using a unique secondary key when necessary.
- Data types that pass through the cursor without losing precision.
- Explicit `NULL` handling.
- Stability appropriate for the desired pagination behavior.

## 3. Compare keys matching each ORDER BY direction

With:

```sql
ORDER BY created_at DESC, id DESC
```

"After" means:

```sql
created_at < lastCreatedAt
OR (created_at = lastCreatedAt AND id < lastId)
```

For ascending order on both columns, the comparison flips to `>`.

If the two columns have mixed directions, each column must be analyzed individually. For example:

```sql
ORDER BY created_at DESC, id ASC
```

requires:

```sql
created_at < lastCreatedAt
OR (created_at = lastCreatedAt AND id > lastId)
```

Do not apply a single tuple comparison with `<` to mixed sort directions without checking the semantics.

The primary examples below use PostgreSQL, `LIMIT`, and descending order for both timestamp and ID. For other database systems, row-limiting syntax and plan behavior must be adjusted accordingly.

## 4. Illustrative schema and index

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(16, 2) NOT NULL
);

CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

In the sample query, `tenant_id` and `status` are equality predicates; the trailing part of the index matches the seek order.

Indexes should not be chosen solely from column names appearing in SQL. If real queries include additional filters, non-fixed statuses, or multiple sort options, selectivity and execution plans must be re-evaluated.

An index suited for a query with `status = ...` is not necessarily optimal for a query that omits the status filter altogether. Do not assume one composite index serves every dynamic SQL variant well.

## 5. Key and result row models in Java

### 5.1. Page key

```java
package example.orders;

import java.time.OffsetDateTime;
import java.util.Objects;

public final class OrderAnchor {
    private final OffsetDateTime createdAt;
    private final long id;

    public OrderAnchor(OffsetDateTime createdAt, long id) {
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
        this.id = id;
    }

    public OffsetDateTime getCreatedAt() {
        return createdAt;
    }

    public long getId() {
        return id;
    }
}
```

When an anchor object exists, it always holds the complete key pair. The first page passes `null` for the anchor itself, rather than accepting two separate parameters where one half could be missing.

### 5.2. Result row

```java
package example.orders;

import java.math.BigDecimal;
import java.time.OffsetDateTime;

public class OrderRow {
    private long id;
    private OffsetDateTime createdAt;
    private BigDecimal totalAmount;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public OffsetDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(OffsetDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

The example uses `OffsetDateTime` for a timezone-aware PostgreSQL column with corresponding driver and MyBatis mapping support. When designing a cursor, preserve the exact timestamp value received from the database rather than rounding down to seconds or converting through a display string that loses precision.

## 6. Mapper and dynamic SQL for first/subsequent pages

Mapper interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderRow> seekPage(@Param("tenantId") long tenantId,
                            @Param("status") String status,
                            @Param("anchor") OrderAnchor anchor,
                            @Param("fetchLimit") int fetchLimit);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderMapper">
    <resultMap id="orderRowResult" type="example.orders.OrderRow">
        <id property="id" column="id"/>
        <result property="createdAt" column="created_at"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="seekPage"
            resultMap="orderRowResult"
            useCache="false">
        SELECT id, created_at, total_amount
        FROM orders
        WHERE tenant_id = #{tenantId}
          AND status = #{status}

        <if test="anchor != null">
            AND (
                created_at &lt; #{anchor.createdAt}
                OR (
                    created_at = #{anchor.createdAt}
                    AND id &lt; #{anchor.id}
                )
            )
        </if>

        ORDER BY created_at DESC, id DESC
        LIMIT #{fetchLimit}
    </select>
</mapper>
```

Important details:

- The seek condition group is wrapped in parentheses so `OR` does not drop the tenant/status constraints.
- The `<` operator is written as `&lt;` inside XML content.
- Use `#{...}` for values; do not interpolate timestamps, IDs, or limits with `${...}`.
- The first page has no anchor, so no seek boundary is added.
- `useCache=false` disables the second-level cache for this query; it does not disable the local cache.

A dangerous mistake is writing:

```sql
WHERE tenant_id = ?
  AND status = ?
  AND created_at < ?
  OR (created_at = ? AND id < ?)
```

The trailing `OR` branch is no longer constrained by tenant/status as intended due to operator precedence. The seek condition must be properly grouped as shown in the complete XML.

### 6.1. Tuple comparison in PostgreSQL

For two non-null columns both ordered descending as in this example, one can consider the form:

```sql
AND (created_at, id) < (#{anchor.createdAt}, #{anchor.id})
```

This expresses lexicographical comparison and can be convenient for index-based plans in PostgreSQL. In XML, `<` must still be escaped.

Do not assume the two forms always produce identical plans across every database system or filter combination. Use `EXPLAIN` and representative data to choose the appropriate approach.

## 7. Fetching one extra row to check whether more pages exist

Running `COUNT(*)` on every page is not strictly necessary to determine whether a next page exists. You can fetch `pageSize + 1` rows:

```java
public record OrderPage(
        List<OrderRow> items,
        boolean hasMore,
        OrderAnchor nextAnchor) {
}
```

Records require a Java version with record support. If the project uses an older Java version, replace it with an equivalent DTO class.

An illustrative read service:

```java
@Service
public class OrderQueryService {
    private final OrderMapper orderMapper;

    public OrderQueryService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(readOnly = true)
    public OrderPage loadPage(
            long tenantId, String status, OrderAnchor anchor, int pageSize) {
        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException("pageSize must be within 1..200");
        }

        List<OrderRow> fetched = orderMapper.seekPage(
                tenantId, status, anchor, pageSize + 1);

        boolean hasMore = fetched.size() > pageSize;
        int returnedSize = Math.min(fetched.size(), pageSize);
        List<OrderRow> items = new ArrayList<>(
                fetched.subList(0, returnedSize));

        OrderAnchor nextAnchor = null;
        if (hasMore) {
            OrderRow lastReturned = items.get(items.size() - 1);
            nextAnchor = new OrderAnchor(
                    lastReturned.getCreatedAt(),
                    lastReturned.getId());
        }

        return new OrderPage(items, hasMore, nextAnchor);
    }
}
```

Java imports include `List` and `ArrayList`; service and transaction annotations belong to Spring. The classes `OrderMapper`, `OrderRow`, `OrderAnchor`, and `OrderPage` reside in packages matching the project.

The limit of 200 is an illustrative choice to bound the amount of data per read. Actual values should suit row sizes and application load.

The next anchor must be taken from the last row actually returned to the client, not from the extra `(pageSize + 1)`-th row. Using the extra row as the anchor without returning it causes the next page to skip that row.

The list is copied so it does not keep a `subList` view backed by the full source list. This does not automatically make `OrderRow` beans immutable; avoid mutating keys after using them to construct a cursor.

## 8. Public cursors should be bound to filters

In APIs, timestamps and IDs are usually not exposed separately as free-form parameters, but instead packaged into a cursor. Its logical payload might look like:

```json
{
  "version": 1,
  "tenantId": 42,
  "status": "PAID",
  "sort": "createdAtDescIdDesc",
  "createdAt": "2026-01-10T08:15:30.123456Z",
  "id": 120045
}
```

This describes the cursor's data model, not a mandatory wire transport format.

Checks to perform:

- The cursor has the expected version and all required fields.
- Filters and sort order match the current query.
- Tenant and access permissions are still determined from the authenticated context, rather than merely trusting values inside the cursor.
- Timestamp and ID are decoded into the right types without losing precision.
- Input length and structure fall within reasonable limits.

Base64 is merely a representation encoding and does not protect integrity on its own. If the cursor needs tamper resistance, use signing or protection mechanisms matching the API design.

Do not use a cursor from a `PAID` filter to continue a `CANCELLED` query without handling it. The key pair might still be type-valid, but the starting point no longer matches what the user expects.

## 9. IDs or timestamps must not lose precision

If the database ID is `BIGINT`, some clients use numeric types that cannot accurately represent every 64-bit integer. String-encoded cursors or an appropriate serialization contract help avoid client-side ID rounding.

Similarly, if the database stores fractional seconds down to microseconds while the cursor only retains milliseconds or seconds, comparison predicates can skip or duplicate rows at boundaries.

Construct cursors from values of result rows as read by the driver, preserving required precision, and never substitute a service-generated current timestamp for the last row's key.

## 10. Data changing during pagination

Keyset reduces the index-shifting problem caused by `OFFSET`, but it does not by default create an immutable snapshot across multiple requests.

### 10.1. New rows inserted

With newest-first ordering, new rows positioned ahead of the anchor generally do not appear on subsequent pages being traversed. Users can reload from the beginning to see them.

If the system inserts a row with an older timestamp falling behind the anchor, that row may appear on a later page. This can suit a live feed, though it does not mean the result set was frozen as of the first page.

### 10.2. Rows deleted

Deleted rows are no longer returned. Unlike skipping by row position, keyset cursors rely on key values, so the anchor row does not need to remain in the table for comparison to work.

### 10.3. Sort keys or filters changing

If an order's `created_at` changes, it can move from before the anchor to after it or vice versa, causing duplicates or omissions across the traversal.

Even if the key stays unchanged, a status transitioning into or out of a filter alters the result set. Therefore, prefer stable sort keys and clearly document the API's consistency guarantees.

### 10.4. When a fixed export dataset is needed

A report export job may need a more stable dataset than a live feed. Options include database snapshots, fixing a list of IDs, or a capture mechanism matching business requirements.

Holding a snapshot transaction open for a very long time incurs resource and operational costs, so do not extend a transaction across the entire export without evaluating it.

An upper bound like `id <= highWatermark` can exclude newer IDs under a suitable ID generation model, but it does not freeze updates or deletes. It must also account for cases where IDs are allocated early and committed later; monotonically generated IDs do not guarantee commit order.

## 11. Paginating by a single ID key

If the requirement is simply to scan ascending by a unique ID without timestamps:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = #{tenantId}
  AND id > #{lastId}
ORDER BY id ASC
LIMIT #{fetchLimit}
```

The first page can use a SQL branch without the `id > ...` predicate, or a starting bound matching the ID domain. Do not blindly assume `0` if the system can have zero or negative IDs.

Contiguous IDs are not required. Gaps from deletions or sequence allocation still work properly because keyset compares values rather than adding `pageSize` to an ID to guess the next page.

Switching from timestamp order to ID order only makes sense when it satisfies business requirements. Do not assume larger IDs always equate to newer creation times in every system.

## 12. Previous page and reverse direction

Given a current page returned in `created_at DESC, id DESC` order, fetching the closest preceding rows can use the first row of the current page as the anchor:

```sql
WHERE (created_at, id) > (#{firstCreatedAt}, #{firstId})
ORDER BY created_at ASC, id ASC
LIMIT #{fetchLimit}
```

After fetching the closest group in ascending order, drop the extra row if using the `pageSize + 1` technique, and then reverse the returned rows to keep the UI in descending order.

Do not mechanically flip the sign to `>` while keeping `ORDER BY DESC`. That fetches the newest group across the entire preceding range rather than the adjacent previous page.

Bidirectional cursors must clearly express direction and boundary keys. If the product only needs forward progression, adding bidirectional navigation adds unnecessary API complexity.

## 13. NULLs and multiple sort options

The main example uses `created_at NOT NULL` to simplify comparisons. If a key allows nulls, standard comparisons against null do not evaluate to true/false like normal values, and `NULLS FIRST/LAST` affects row placement.

Null groups or consistent sort/comparison expressions must be designed explicitly, along with supporting indexes if needed. Do not blindly add `COALESCE` with an arbitrary sentinel into conditions while leaving everything else untouched without checking ordering and execution plans.

If the API allows selecting sort options, each sort requires its own cursor keys and matching seek predicates. Column names and sort directions cannot be bound with `#{...}` like regular values; map from a controlled set of choices to explicit SQL branches rather than passing client sort strings directly into `${...}`.

## 14. Bounding memory when reading many pages

Keyset bounds the data volume of a single SQL statement, but it does not automatically bound total memory across a Java job.

A job can still run out of memory if it:

- Accumulates every page into one large list.
- Keeps a long-lived session holding many results in its local cache.
- Retains all DTOs waiting to write or export at the end.
- Leaves in-flight work unbounded in a processing pipeline.

Process and release each batch as needed, with an appropriate session/transaction lifecycle. If independent per-page reads are needed, evaluate local cache configuration and per-page transactions; changing that also affects cross-traversal consistency, so choose deliberately.

Do not use `RowBounds` as proof that SQL is seeking on the database. Verify that the actual SQL contains the key predicates and limit for the target database system.

## 15. Inspecting execution plans and performance

With PostgreSQL, use execution plans on representative data to evaluate:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND (created_at, id) < (
      TIMESTAMPTZ '2026-01-10 08:15:30.123456+00',
      120045
  )
ORDER BY created_at DESC, id DESC
LIMIT 51;
```

`ANALYZE` executes the query to collect metrics. The example is a read query; when applying plan analysis tools to other statements, understand the side effects of the statement itself.

Compare shallow and deep positions while observing:

- Number of rows read/filtered out before returning enough rows for the page.
- Index usage and whether an extra sort step occurs.
- I/O, buffers, and execution time.
- Whether additional filters cause scanning many non-matching rows.

Keyset does not guarantee constant time for every query. If filters are poorly supported, data distribution is skewed, or joins are complex, the database can still do substantial work before finding enough rows.

## 16. Testing correctness at page boundaries

On an unchanging dataset, iterate through all pages using the cursor and verify that each matching ID appears exactly once in the expected order. This check is more important than merely verifying the first page has the expected row count.

| Scenario | What to verify |
|---|---|
| Multiple rows with the same timestamp | Remaining rows in the boundary timestamp group are not skipped |
| First page without anchor | SQL does not include seek conditions |
| Empty result | Does not generate an invalid next cursor |
| Exactly `pageSize` rows | Does not report more pages merely because the current page is full |
| `pageSize + 1` rows available | Returns the exact page size and cursor from the last returned row |
| Gaps in IDs | Does not depend on contiguous IDs |
| Very large IDs / fractional timestamps | Cursor does not lose precision |
| Changing tenant/status/sort | Cursor is not reused outside its contract |
| Deleted anchor row | Subsequent page still works based on key values |
| Concurrent inserts/updates | Behavior matches the documented consistency guarantees |
| Mixed-direction or nullable sorts | Seek comparisons match `ORDER BY` exactly |

For concurrency tests, do not assert "never miss or duplicate under any modification" unless the API provides a snapshot. Define the expected behavior when keys or filters change upfront, and test against that contract.

## 17. Selection criteria

Choose keyset pagination when users or jobs traverse data sequentially, tables grow large, and a stable index-supported key can be designed. Keep offset or another mechanism when the primary requirement is jumping to arbitrary page numbers and the cost remains acceptable.

In MyBatis, seek SQL, result mapping, and cursor parameters must stay consistent. When composite keys, indexes, page boundaries, and consistency requirements are clearly designed, keyset enables deep queries to avoid skipping vast numbers of positions and allows processing large datasets in manageable batches.